import csv
from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.db.models.functions import TruncDate, TruncMonth
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import (
    DeviceForm,
    EnterpriseForm,
    ImportUploadForm,
    IntegrationConfigForm,
    LoginForm,
    PrintDispatchForm,
    PrintTemplateForm,
    ProductTypeForm,
    UserCreateForm,
    WarehouseForm,
)
from .models import (
    Alert,
    Device,
    Enterprise,
    GeneratedReport,
    ImportRecord,
    IntegrationConfig,
    LifecycleEvent,
    PrintDispatch,
    PrintTemplate,
    Product,
    ProductType,
    TransportRecord,
    User,
    Warehouse,
)

STATUS_COLORS = {
    'produced': '#2f6bff',
    'stored': '#12b886',
    'shipped': '#f59f00',
    'transporting': '#7048e8',
    'sold': '#0ca678',
    'used_blast': '#e8590c',
    'used_research': '#1098ad',
    'abnormal': '#e03131',
}


def _status_distribution():
    counts = {row['status']: row['c'] for row in Product.objects.values('status').annotate(c=Count('id'))}
    labels = dict(Product.Status.choices)
    total = sum(counts.values()) or 1
    dist = []
    for key, label in labels.items():
        value = counts.get(key, 0)
        dist.append({
            'key': key,
            'label': label,
            'value': value,
            'percent': round(value * 100 / total, 1),
            'color': STATUS_COLORS[key],
        })
    return dist


def _daily_trend(days=7):
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    rows = (
        LifecycleEvent.objects.filter(occurred_at__date__gte=start)
        .annotate(day=TruncDate('occurred_at'))
        .values('day', 'status')
        .annotate(c=Count('id'))
    )
    buckets = {}
    for row in rows:
        buckets.setdefault(row['day'], {})[row['status']] = row['c']
    labels, produced, stored, shipped = [], [], [], []
    for i in range(days):
        d = start + timedelta(days=i)
        labels.append(d.strftime('%m-%d'))
        day_data = buckets.get(d, {})
        produced.append(day_data.get('produced', 0))
        stored.append(day_data.get('stored', 0))
        shipped.append(day_data.get('shipped', 0))
    return {'labels': labels, 'produced': produced, 'stored': stored, 'shipped': shipped}


def _page(request, queryset, per_page=10):
    return Paginator(queryset, per_page).get_page(request.GET.get('page'))


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    form = LoginForm(request.POST or None)
    error = ''
    if request.method == 'POST' and form.is_valid():
        user = authenticate(
            request,
            username=form.cleaned_data['username'],
            password=form.cleaned_data['password'],
        )
        if user:
            login(request, user)
            return redirect(request.GET.get('next') or 'dashboard')
        error = '账号或密码错误，请重新输入'
    return render(request, 'core/login.html', {'form': form, 'error': error})


def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def dashboard(request):
    today = timezone.localdate()
    yesterday = today - timedelta(days=1)
    total_products = Product.objects.count()
    today_added = Product.objects.filter(created_at__date=today).count()
    yesterday_added = Product.objects.filter(created_at__date=yesterday).count()
    total_devices = Device.objects.count()
    online_devices = Device.objects.filter(status=Device.Status.ONLINE).count()
    transporting = Product.objects.filter(status=Product.Status.TRANSPORTING).count()
    open_alerts = Alert.objects.exclude(status=Alert.Status.CLOSED)
    high_alerts = open_alerts.filter(level=Alert.Level.HIGH).count()

    device_type_dist = [
        {'label': dict(Device.Type.choices)[row['device_type']], 'value': row['c']}
        for row in Device.objects.values('device_type').annotate(c=Count('id'))
    ]
    device_online_rate = round(online_devices * 100 / total_devices, 1) if total_devices else 0

    context = {
        'active': 'dashboard',
        'page_title': '数据概览',
        'total_products': total_products,
        'today_added': today_added,
        'product_delta': today_added - yesterday_added,
        'online_devices': online_devices,
        'total_devices': total_devices,
        'device_online_rate': device_online_rate,
        'transporting': transporting,
        'open_alert_count': open_alerts.count(),
        'high_alerts': high_alerts,
        'status_dist': _status_distribution(),
        'trend': _daily_trend(7),
        'recent_events': LifecycleEvent.objects.select_related('product').order_by('-occurred_at')[:8],
        'recent_alerts': Alert.objects.select_related('device').order_by('-created_at')[:5],
        'device_type_dist': device_type_dist,
    }
    return render(request, 'core/dashboard.html', context)


@login_required
def bigscreen(request):
    online_devices = Device.objects.filter(status=Device.Status.ONLINE).count()
    total_devices = Device.objects.count()
    open_alerts = Alert.objects.exclude(status=Alert.Status.CLOSED)
    context = {
        'page_title': '数据大屏',
        'total_products': Product.objects.count(),
        'online_devices': online_devices,
        'total_devices': total_devices,
        'transporting': Product.objects.filter(status=Product.Status.TRANSPORTING).count(),
        'open_alert_count': open_alerts.count(),
        'status_dist': _status_distribution(),
        'trend': _daily_trend(7),
        'recent_events': LifecycleEvent.objects.select_related('product').order_by('-occurred_at')[:10],
        'recent_alerts': Alert.objects.order_by('-created_at')[:6],
        'online_device_list': Device.objects.filter(status=Device.Status.ONLINE)[:8],
        'transport_list': TransportRecord.objects.filter(status=TransportRecord.Status.ON_WAY)[:5],
    }
    return render(request, 'core/bigscreen.html', context)


@login_required
def devices(request):
    if request.method == 'POST':
        form = DeviceForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '设备注册成功，已加入终端列表')
            return redirect('devices')
    queryset = Device.objects.select_related('enterprise', 'factory')
    q = request.GET.get('q', '').strip()
    device_type = request.GET.get('type', '')
    status = request.GET.get('status', '')
    enterprise_id = request.GET.get('enterprise', '')
    if q:
        queryset = queryset.filter(Q(device_id__icontains=q) | Q(name__icontains=q))
    if device_type:
        queryset = queryset.filter(device_type=device_type)
    if status:
        queryset = queryset.filter(status=status)
    if enterprise_id:
        queryset = queryset.filter(enterprise_id=enterprise_id)
    context = {
        'active': 'devices',
        'page_title': '终端设备管理',
        'page_obj': _page(request, queryset.order_by('-id'), 10),
        'form': DeviceForm(),
        'device_types': Device.Type.choices,
        'statuses': Device.Status.choices,
        'enterprises': Enterprise.objects.all(),
        'online_count': Device.objects.filter(status=Device.Status.ONLINE).count(),
        'total_count': Device.objects.count(),
        'q': q,
        'selected_type': device_type,
        'selected_status': status,
        'selected_enterprise': enterprise_id,
    }
    return render(request, 'core/devices.html', context)


@login_required
def print_templates(request):
    if request.method == 'POST':
        form = PrintTemplateForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '打印模板已创建')
            return redirect('print_templates')
    queryset = PrintTemplate.objects.select_related('product_type', 'enterprise')
    q = request.GET.get('q', '').strip()
    if q:
        queryset = queryset.filter(name__icontains=q)
    context = {
        'active': 'print_templates',
        'page_title': '标签打印模板',
        'page_obj': _page(request, queryset.order_by('-id')),
        'form': PrintTemplateForm(),
        'q': q,
    }
    return render(request, 'core/print_templates.html', context)


@login_required
def print_dispatches(request):
    if request.method == 'POST':
        form = PrintDispatchForm(request.POST)
        if form.is_valid():
            dispatch = form.save(commit=False)
            dispatch.operator = request.user
            dispatch.save()
            messages.success(request, '打印内容已下发到目标产线')
            return redirect('print_dispatches')
    queryset = PrintDispatch.objects.select_related('template', 'operator')
    status = request.GET.get('status', '')
    if status:
        queryset = queryset.filter(status=status)
    context = {
        'active': 'print_dispatches',
        'page_title': '打印下发记录',
        'page_obj': _page(request, queryset.order_by('-created_at')),
        'form': PrintDispatchForm(),
        'statuses': PrintDispatch.Status.choices,
        'selected_status': status,
    }
    return render(request, 'core/print_dispatches.html', context)


@login_required
def products(request):
    queryset = Product.objects.select_related('product_type', 'enterprise')
    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', '')
    product_type_id = request.GET.get('product_type', '')
    enterprise_id = request.GET.get('enterprise', '')
    date_from = request.GET.get('date_from', '')
    date_to = request.GET.get('date_to', '')
    if q:
        queryset = queryset.filter(Q(epc__icontains=q) | Q(tid__icontains=q) | Q(batch_number__icontains=q))
    if status:
        queryset = queryset.filter(status=status)
    if product_type_id:
        queryset = queryset.filter(product_type_id=product_type_id)
    if enterprise_id:
        queryset = queryset.filter(enterprise_id=enterprise_id)
    if date_from:
        queryset = queryset.filter(production_date__gte=date_from)
    if date_to:
        queryset = queryset.filter(production_date__lte=date_to)
    context = {
        'active': 'products',
        'page_title': '产品生命周期查询',
        'page_obj': _page(request, queryset.order_by('-status_time'), 12),
        'statuses': Product.Status.choices,
        'product_types': ProductType.objects.all(),
        'enterprises': Enterprise.objects.all(),
        'q': q,
        'selected_status': status,
        'selected_product_type': product_type_id,
        'selected_enterprise': enterprise_id,
        'date_from': date_from,
        'date_to': date_to,
        'total_count': queryset.count(),
    }
    return render(request, 'core/products.html', context)


@login_required
def product_detail(request, epc):
    product = get_object_or_404(
        Product.objects.select_related('product_type', 'enterprise'), epc=epc
    )
    context = {
        'active': 'products',
        'page_title': '产品详情',
        'product': product,
        'events': product.events.all(),
    }
    return render(request, 'core/product_detail.html', context)


@login_required
def statistics(request):
    status_dist = _status_distribution()
    enterprise_stats = [
        {'label': row['enterprise__name'] or '未归属', 'value': row['c']}
        for row in Product.objects.values('enterprise__name').annotate(c=Count('id')).order_by('-c')[:6]
    ]
    type_stats = [
        {'label': row['product_type__name'] or '未分类', 'value': row['c']}
        for row in Product.objects.values('product_type__name').annotate(c=Count('id')).order_by('-c')[:6]
    ]
    if not type_stats:
        type_stats = [{'label': '暂无数据', 'value': 0}]

    first = timezone.localdate().replace(day=1)
    months, month_labels = [], []
    for i in range(5, -1, -1):
        year = first.year
        month = first.month - i
        while month <= 0:
            month += 12
            year -= 1
        months.append((year, month))
        month_labels.append(f'{month}月')
    produced_map = {
        (row['month'].year, row['month'].month): row['c']
        for row in LifecycleEvent.objects.filter(status='produced')
        .annotate(month=TruncMonth('occurred_at')).values('month').annotate(c=Count('id'))
        if row['month']
    }
    stored_map = {
        (row['month'].year, row['month'].month): row['c']
        for row in LifecycleEvent.objects.filter(status='stored')
        .annotate(month=TruncMonth('occurred_at')).values('month').annotate(c=Count('id'))
        if row['month']
    }
    monthly = {
        'labels': month_labels,
        'produced': [produced_map.get(m, 0) for m in months],
        'stored': [stored_map.get(m, 0) for m in months],
    }

    total = Product.objects.count() or 1
    abnormal = Product.objects.filter(status=Product.Status.ABNORMAL).count()
    finished = Product.objects.filter(
        status__in=[Product.Status.SOLD, Product.Status.USED_BLAST, Product.Status.USED_RESEARCH]
    ).count()
    context = {
        'active': 'statistics',
        'page_title': '数据统计',
        'status_dist': status_dist,
        'enterprise_stats': enterprise_stats,
        'type_stats': type_stats,
        'monthly': monthly,
        'total_products': Product.objects.count(),
        'normal_rate': round((total - abnormal) * 100 / total, 1),
        'finished_rate': round(finished * 100 / total, 1),
    }
    return render(request, 'core/statistics.html', context)


@login_required
def reports(request):
    if request.method == 'POST':
        GeneratedReport.objects.create(
            name=request.POST.get('name') or '未命名报表',
            report_type=request.POST.get('report_type') or '产品状态汇总报表',
            period=request.POST.get('period') or '本月',
            file_format=request.POST.get('file_format') or 'excel',
            created_by=request.user,
            status='已生成',
        )
        messages.success(request, '报表已生成，可在列表中下载')
        return redirect('reports')
    context = {
        'active': 'reports',
        'page_title': '统计报表',
        'page_obj': _page(request, GeneratedReport.objects.order_by('-created_at')),
        'report_types': ['产品状态汇总报表', '产品流向追踪报表', '库存快照报表', '异常分析报表', '企业生产/销售/使用统计报表'],
        'formats': GeneratedReport.Format.choices,
    }
    return render(request, 'core/reports.html', context)


@login_required
def report_download(request, pk):
    get_object_or_404(GeneratedReport, pk=pk)
    response = HttpResponse(content_type='text/csv; charset=utf-8-sig')
    response['Content-Disposition'] = f'attachment; filename="report_{pk}.csv"'
    writer = csv.writer(response)
    writer.writerow(['状态', '数量', '占比(%)'])
    for item in _status_distribution():
        writer.writerow([item['label'], item['value'], item['percent']])
    return response


HEADER_MAP = {
    'epc': 'epc', 'epc号': 'epc',
    'tid': 'tid', 'tid号': 'tid',
    '产品类型': 'product_type', 'product_name': 'product_type', '产品名称': 'product_type',
    '规格型号': 'spec', 'spec': 'spec',
    '生产厂家': 'manufacturer', 'manufacturer': 'manufacturer',
    '许可证号': 'license_no', 'license_number': 'license_no',
    '生产日期': 'production_date', 'production_date': 'production_date',
    '批号': 'batch_number', 'batch_number': 'batch_number',
    '包装方式': 'package_method', 'package_method': 'package_method',
    '数量': 'quantity', 'quantity': 'quantity',
}


def _parse_date(value):
    if not value:
        return timezone.localdate()
    if isinstance(value, datetime):
        return value.date()
    if hasattr(value, 'year') and hasattr(value, 'month'):
        return value
    for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y.%m.%d'):
        try:
            return datetime.strptime(str(value).strip(), fmt).date()
        except ValueError:
            continue
    return timezone.localdate()


def _handle_import(request, upload):
    from openpyxl import load_workbook

    try:
        workbook = load_workbook(upload, read_only=True, data_only=True)
    except Exception:
        messages.error(request, '文件解析失败，请上传有效的 .xlsx 文件')
        return

    sheet = workbook.active
    rows = sheet.iter_rows(values_only=True)
    headers = next(rows, None)
    if not headers:
        messages.error(request, '文件内容为空')
        return

    columns = {}
    for idx, header in enumerate(headers):
        key = HEADER_MAP.get(str(header or '').strip().lower().replace(' ', ''))
        if key:
            columns[key] = idx

    if 'epc' not in columns:
        messages.error(request, '未找到 EPC 号列，请使用导入模板或配置列名映射')
        return

    strategy = request.POST.get('duplicate_strategy', 'skip')
    enterprise = request.user.enterprise or Enterprise.objects.filter(
        enterprise_type=Enterprise.Type.PRODUCER
    ).first()
    total = success = failed = skipped = 0

    for row in rows:
        if row is None or all(v is None for v in row):
            continue
        total += 1
        if total > 1000:
            break
        try:
            def cell(key):
                idx = columns.get(key)
                return row[idx] if idx is not None and idx < len(row) else None

            epc = str(cell('epc') or '').strip()
            if not epc:
                failed += 1
                continue
            product_type_name = str(cell('product_type') or '').strip()
            product_type = None
            if product_type_name:
                product_type, _ = ProductType.objects.get_or_create(name=product_type_name)

            existing = Product.objects.filter(epc=epc).first()
            if existing:
                if strategy == 'update':
                    existing.tid = str(cell('tid') or existing.tid or '')
                    existing.spec = str(cell('spec') or existing.spec or '')
                    existing.manufacturer = str(cell('manufacturer') or existing.manufacturer or '')
                    existing.batch_number = str(cell('batch_number') or existing.batch_number or '')
                    if product_type:
                        existing.product_type = product_type
                    existing.save()
                    success += 1
                else:
                    skipped += 1
                continue

            try:
                quantity = int(cell('quantity') or 1)
            except (TypeError, ValueError):
                quantity = 1

            product = Product.objects.create(
                epc=epc,
                tid=str(cell('tid') or ''),
                product_type=product_type,
                spec=str(cell('spec') or ''),
                manufacturer=str(cell('manufacturer') or ''),
                license_no=str(cell('license_no') or ''),
                production_date=_parse_date(cell('production_date')),
                batch_number=str(cell('batch_number') or ''),
                package_method=str(cell('package_method') or ''),
                quantity=quantity,
                status=Product.Status.PRODUCED,
                enterprise=enterprise,
                status_time=timezone.now(),
            )
            LifecycleEvent.objects.create(
                product=product,
                status=Product.Status.PRODUCED,
                occurred_at=timezone.now(),
                location=enterprise.address if enterprise else '',
                source='Excel 导入',
                description='工厂原有数据导入',
            )
            success += 1
        except Exception:
            failed += 1

    status = ImportRecord.Status.SUCCESS
    if failed and not success:
        status = ImportRecord.Status.FAILED
    elif failed or skipped:
        status = ImportRecord.Status.PARTIAL

    ImportRecord.objects.create(
        filename=upload.name,
        operator=request.user,
        total=total,
        success_count=success,
        failed_count=failed,
        skipped_count=skipped,
        status=status,
    )
    messages.success(request, f'导入完成：共 {total} 条，成功 {success}，跳过 {skipped}，失败 {failed}')


@login_required
def imports(request):
    if request.method == 'POST':
        form = ImportUploadForm(request.POST, request.FILES)
        if form.is_valid():
            _handle_import(request, request.FILES['data_file'])
            return redirect('imports')
    else:
        form = ImportUploadForm()
    context = {
        'active': 'imports',
        'page_title': '工厂原有数据导入',
        'form': form,
        'page_obj': _page(request, ImportRecord.objects.select_related('operator').order_by('-created_at')),
    }
    return render(request, 'core/imports.html', context)


@login_required
def import_template_download(request):
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = '产品数据导入'
    sheet.append(['EPC号', 'TID号', '产品类型', '规格型号', '生产厂家', '许可证号', '生产日期', '批号', '包装方式', '数量'])
    sheet.append(['E28011606000020123456A01', 'E28011606000020123456', '乳化炸药', 'Φ32mm×200g',
                  '山西江阳兴安民爆器材', 'MB140', '2026-12-01', 'BATCH-20261201-001', '箱装', 24])
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="product_import_template.xlsx"'
    workbook.save(response)
    return response


@login_required
def transport(request):
    queryset = TransportRecord.objects.all()
    status = request.GET.get('status', '')
    if status:
        queryset = queryset.filter(status=status)
    context = {
        'active': 'transport',
        'page_title': '运输监控',
        'page_obj': _page(request, queryset.order_by('-updated_at'), 10),
        'statuses': TransportRecord.Status.choices,
        'selected_status': status,
        'on_way_count': TransportRecord.objects.filter(status=TransportRecord.Status.ON_WAY).count(),
        'abnormal_count': TransportRecord.objects.filter(status=TransportRecord.Status.ABNORMAL).count(),
    }
    return render(request, 'core/transport.html', context)


@login_required
def alerts(request):
    if request.method == 'POST':
        alert = get_object_or_404(Alert, pk=request.POST.get('alert_id'))
        action = request.POST.get('action')
        if action == 'confirm':
            alert.status = Alert.Status.CONFIRMED
        elif action == 'process':
            alert.status = Alert.Status.PROCESSING
        elif action == 'close':
            alert.status = Alert.Status.CLOSED
        alert.handler = request.user.get_full_name() or request.user.username
        alert.handled_at = timezone.now()
        alert.save()
        messages.success(request, '告警状态已更新')
        return redirect(request.get_full_path())

    queryset = Alert.objects.select_related('device', 'product')
    level = request.GET.get('level', '')
    status = request.GET.get('status', '')
    alert_type = request.GET.get('type', '')
    if level:
        queryset = queryset.filter(level=level)
    if status:
        queryset = queryset.filter(status=status)
    if alert_type:
        queryset = queryset.filter(alert_type=alert_type)
    context = {
        'active': 'alerts',
        'page_title': '告警中心',
        'page_obj': _page(request, queryset.order_by('-created_at')),
        'levels': Alert.Level.choices,
        'statuses': Alert.Status.choices,
        'types': Alert.Type.choices,
        'selected_level': level,
        'selected_status': status,
        'selected_type': alert_type,
        'open_count': Alert.objects.exclude(status=Alert.Status.CLOSED).count(),
        'high_count': Alert.objects.filter(level=Alert.Level.HIGH).exclude(status=Alert.Status.CLOSED).count(),
    }
    return render(request, 'core/alerts.html', context)


# ---------------------------------------------------------------- 系统设置


@login_required
def settings_enterprises(request):
    if request.method == 'POST':
        form = EnterpriseForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '企业信息已保存')
            return redirect('settings_enterprises')
    context = {
        'active': 'settings_enterprises',
        'page_title': '企业管理',
        'page_obj': _page(request, Enterprise.objects.order_by('-id')),
        'form': EnterpriseForm(),
    }
    return render(request, 'core/settings_enterprises.html', context)


@login_required
def settings_warehouses(request):
    if request.method == 'POST':
        form = WarehouseForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '仓库信息已保存')
            return redirect('settings_warehouses')
    context = {
        'active': 'settings_warehouses',
        'page_title': '仓库管理',
        'page_obj': _page(request, Warehouse.objects.select_related('enterprise').order_by('-id')),
        'form': WarehouseForm(),
    }
    return render(request, 'core/settings_warehouses.html', context)


@login_required
def settings_product_types(request):
    if request.method == 'POST':
        form = ProductTypeForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '产品类型已保存')
            return redirect('settings_product_types')
    context = {
        'active': 'settings_product_types',
        'page_title': '产品类型管理',
        'page_obj': _page(request, ProductType.objects.order_by('-id')),
        'form': ProductTypeForm(),
    }
    return render(request, 'core/settings_product_types.html', context)


@login_required
def settings_users(request):
    if request.method == 'POST':
        form = UserCreateForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '用户账号已创建')
            return redirect('settings_users')
    context = {
        'active': 'settings_users',
        'page_title': '用户管理',
        'page_obj': _page(request, User.objects.select_related('enterprise').order_by('-id')),
        'form': UserCreateForm(),
    }
    return render(request, 'core/settings_users.html', context)


@login_required
def settings_integrations(request):
    if request.method == 'POST':
        form = IntegrationConfigForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '对接配置已保存')
            return redirect('settings_integrations')
    context = {
        'active': 'settings_integrations',
        'page_title': '数据对接配置',
        'page_obj': _page(request, IntegrationConfig.objects.order_by('-id')),
        'form': IntegrationConfigForm(),
    }
    return render(request, 'core/settings_integrations.html', context)
