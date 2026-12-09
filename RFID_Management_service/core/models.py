from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'admin', '管理员'
        ENTERPRISE = 'enterprise', '企业用户'
        SUPERVISOR = 'supervisor', '监管用户'

    role = models.CharField('角色', max_length=20, choices=Role.choices, default=Role.ENTERPRISE)
    enterprise = models.ForeignKey(
        'Enterprise', null=True, blank=True, on_delete=models.SET_NULL, verbose_name='所属企业'
    )
    phone = models.CharField('联系电话', max_length=20, blank=True)

    class Meta:
        verbose_name = '用户'
        verbose_name_plural = '用户'

    @property
    def role_label(self):
        return self.get_role_display()


class Enterprise(models.Model):
    class Type(models.TextChoices):
        PRODUCER = 'producer', '生产企业'
        SELLER = 'seller', '销售企业'
        BLASTER = 'blaster', '爆破公司'
        RESEARCH = 'research', '科研单位'

    name = models.CharField('企业名称', max_length=100)
    license_no = models.CharField('许可证号', max_length=50, blank=True)
    enterprise_type = models.CharField('企业类型', max_length=20, choices=Type.choices, default=Type.PRODUCER)
    address = models.CharField('地址', max_length=200, blank=True)
    contact = models.CharField('联系人', max_length=50, blank=True)
    phone = models.CharField('联系电话', max_length=20, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '企业'
        verbose_name_plural = '企业'
        ordering = ['-id']

    def __str__(self):
        return self.name


class Factory(models.Model):
    enterprise = models.ForeignKey(Enterprise, on_delete=models.CASCADE, verbose_name='所属企业')
    name = models.CharField('分厂/产线名称', max_length=100)
    code = models.CharField('编号', max_length=30, blank=True)

    class Meta:
        verbose_name = '分厂/产线'
        verbose_name_plural = '分厂/产线'

    def __str__(self):
        return f'{self.enterprise.name} / {self.name}'


class Warehouse(models.Model):
    name = models.CharField('仓库名称', max_length=100)
    enterprise = models.ForeignKey(Enterprise, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='所属企业')
    address = models.CharField('位置', max_length=200, blank=True)
    capacity = models.IntegerField('容量(件)', default=0)
    longitude = models.FloatField('经度', null=True, blank=True)
    latitude = models.FloatField('纬度', null=True, blank=True)

    class Meta:
        verbose_name = '仓库'
        verbose_name_plural = '仓库'
        ordering = ['-id']

    def __str__(self):
        return self.name


class ProductType(models.Model):
    name = models.CharField('产品类型', max_length=100)
    spec = models.CharField('规格型号', max_length=100, blank=True)
    category = models.CharField('分类', max_length=50, blank=True)

    class Meta:
        verbose_name = '产品类型'
        verbose_name_plural = '产品类型'
        ordering = ['-id']

    def __str__(self):
        return f'{self.name} {self.spec}'.strip()


class Device(models.Model):
    class Type(models.TextChoices):
        CHANNEL = 'channel', '产线通道机'
        GATE = 'gate', '廊机'
        HANDHELD = 'handheld', '手持设备'
        SCREEN = 'screen', '数据大屏'

    class Status(models.TextChoices):
        ONLINE = 'online', '在线'
        OFFLINE = 'offline', '离线'

    device_id = models.CharField('设备编号', max_length=50, unique=True)
    name = models.CharField('设备名称', max_length=100)
    device_type = models.CharField('设备类型', max_length=20, choices=Type.choices, default=Type.CHANNEL)
    enterprise = models.ForeignKey(Enterprise, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='所属企业')
    factory = models.ForeignKey(Factory, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='所属分厂/产线')
    location = models.CharField('安装位置', max_length=200, blank=True)
    status = models.CharField('在线状态', max_length=10, choices=Status.choices, default=Status.OFFLINE)
    firmware_version = models.CharField('固件版本', max_length=30, blank=True)
    ip_address = models.CharField('IP 地址', max_length=50, blank=True)
    last_heartbeat = models.DateTimeField('最近心跳', null=True, blank=True)
    installed_at = models.DateField('安装日期', null=True, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '终端设备'
        verbose_name_plural = '终端设备'
        ordering = ['-id']

    def __str__(self):
        return f'{self.name} ({self.device_id})'


class PrintTemplate(models.Model):
    name = models.CharField('模板名称', max_length=100)
    product_type = models.ForeignKey(ProductType, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='产品类型')
    enterprise = models.ForeignKey(Enterprise, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='所属企业')
    manufacturer = models.CharField('生产厂家', max_length=100, blank=True)
    license_no = models.CharField('许可证号', max_length=50, blank=True)
    package_method = models.CharField('包装方式', max_length=50, blank=True)
    quantity = models.IntegerField('数量', default=1)
    content = models.JSONField('模板字段', default=dict, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '打印模板'
        verbose_name_plural = '打印模板'
        ordering = ['-id']

    def __str__(self):
        return self.name


class PrintDispatch(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', '待确认'
        SUCCESS = 'success', '已确认'
        FAILED = 'failed', '失败'

    template = models.ForeignKey(PrintTemplate, on_delete=models.CASCADE, verbose_name='打印模板')
    factory_name = models.CharField('目标分厂/产线', max_length=100)
    summary = models.CharField('内容摘要', max_length=200, blank=True)
    operator = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='操作人')
    status = models.CharField('下发状态', max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField('下发时间', auto_now_add=True)

    class Meta:
        verbose_name = '打印下发记录'
        verbose_name_plural = '打印下发记录'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.template.name} -> {self.factory_name}'


class Product(models.Model):
    class Status(models.TextChoices):
        PRODUCED = 'produced', '已生产'
        STORED = 'stored', '已入库'
        SHIPPED = 'shipped', '已出库'
        TRANSPORTING = 'transporting', '运输中'
        SOLD = 'sold', '已销售'
        USED_BLAST = 'used_blast', '已使用(爆破)'
        USED_RESEARCH = 'used_research', '已使用(科研)'
        ABNORMAL = 'abnormal', '异常'

    epc = models.CharField('EPC 号', max_length=64, unique=True)
    tid = models.CharField('TID 号', max_length=64, blank=True)
    product_type = models.ForeignKey(ProductType, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='产品类型')
    spec = models.CharField('规格型号', max_length=100, blank=True)
    manufacturer = models.CharField('生产厂家', max_length=100, blank=True)
    license_no = models.CharField('许可证号', max_length=50, blank=True)
    production_date = models.DateField('生产日期', null=True, blank=True)
    batch_number = models.CharField('批号', max_length=60, blank=True)
    package_method = models.CharField('包装方式', max_length=50, blank=True)
    quantity = models.IntegerField('数量', default=1)
    status = models.CharField('当前状态', max_length=20, choices=Status.choices, default=Status.PRODUCED)
    enterprise = models.ForeignKey(Enterprise, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='生产企业')
    longitude = models.FloatField('经度', null=True, blank=True)
    latitude = models.FloatField('纬度', null=True, blank=True)
    status_time = models.DateTimeField('状态时间', null=True, blank=True)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)

    class Meta:
        verbose_name = '产品'
        verbose_name_plural = '产品'
        ordering = ['-status_time']

    def __str__(self):
        return self.epc

    @property
    def status_label(self):
        return self.get_status_display()


class LifecycleEvent(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='events', verbose_name='产品')
    status = models.CharField('状态', max_length=20, choices=Product.Status.choices)
    occurred_at = models.DateTimeField('发生时间')
    location = models.CharField('地点', max_length=200, blank=True)
    longitude = models.FloatField('经度', null=True, blank=True)
    latitude = models.FloatField('纬度', null=True, blank=True)
    source = models.CharField('数据来源', max_length=50, blank=True)
    description = models.CharField('说明', max_length=200, blank=True)
    detail = models.JSONField('详细数据', default=dict, blank=True)

    class Meta:
        verbose_name = '生命周期记录'
        verbose_name_plural = '生命周期记录'
        ordering = ['occurred_at']

    def __str__(self):
        return f'{self.product.epc} - {self.get_status_display()}'


class TransportRecord(models.Model):
    class Status(models.TextChoices):
        DEPARTED = 'departed', '出发'
        ON_WAY = 'on_way', '在途'
        ARRIVED = 'arrived', '到达'
        ABNORMAL = 'abnormal', '异常'

    transport_id = models.CharField('运输任务号', max_length=50, unique=True)
    vehicle_plate = models.CharField('车牌号', max_length=20, blank=True)
    driver_name = models.CharField('驾驶员', max_length=30, blank=True)
    departure = models.CharField('出发地', max_length=100, blank=True)
    destination = models.CharField('目的地', max_length=100, blank=True)
    status = models.CharField('运输状态', max_length=20, choices=Status.choices, default=Status.ON_WAY)
    longitude = models.FloatField('当前经度', null=True, blank=True)
    latitude = models.FloatField('当前纬度', null=True, blank=True)
    speed = models.FloatField('当前速度(km/h)', default=0)
    product_count = models.IntegerField('产品数量', default=0)
    updated_at = models.DateTimeField('更新时间', auto_now=True)

    class Meta:
        verbose_name = '运输任务'
        verbose_name_plural = '运输任务'
        ordering = ['-updated_at']

    def __str__(self):
        return self.transport_id


class Alert(models.Model):
    class Type(models.TextChoices):
        WRITE_FAIL = 'write_fail', '标签写入失败'
        VERIFY_FAIL = 'verify_fail', '标签校验失败'
        COUNT_MISMATCH = 'count_mismatch', '数量不一致'
        DEVICE_OFFLINE = 'device_offline', '设备离线'
        ROUTE_DEVIATION = 'route_deviation', '运输路线偏离'
        TRANSPORT_TIMEOUT = 'transport_timeout', '运输超时停留'
        DATA_ERROR = 'data_error', '数据异常'
        SYNC_FAIL = 'sync_fail', '第三方同步失败'

    class Level(models.TextChoices):
        HIGH = 'high', '高'
        MEDIUM = 'medium', '中'
        LOW = 'low', '低'

    class Status(models.TextChoices):
        OPEN = 'open', '待处理'
        CONFIRMED = 'confirmed', '已确认'
        PROCESSING = 'processing', '处理中'
        CLOSED = 'closed', '已关闭'

    alert_type = models.CharField('告警类型', max_length=30, choices=Type.choices)
    level = models.CharField('告警级别', max_length=10, choices=Level.choices, default=Level.MEDIUM)
    title = models.CharField('标题', max_length=200)
    content = models.TextField('详情', blank=True)
    device = models.ForeignKey(Device, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='关联设备')
    product = models.ForeignKey(Product, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='关联产品')
    status = models.CharField('处理状态', max_length=20, choices=Status.choices, default=Status.OPEN)
    handler = models.CharField('处理人', max_length=50, blank=True)
    handled_at = models.DateTimeField('处理时间', null=True, blank=True)
    created_at = models.DateTimeField('告警时间', auto_now_add=True)

    class Meta:
        verbose_name = '告警'
        verbose_name_plural = '告警'
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class ImportRecord(models.Model):
    class Status(models.TextChoices):
        SUCCESS = 'success', '导入完成'
        PARTIAL = 'partial', '部分失败'
        FAILED = 'failed', '导入失败'

    filename = models.CharField('文件名', max_length=200)
    operator = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='操作人')
    total = models.IntegerField('总条数', default=0)
    success_count = models.IntegerField('成功', default=0)
    failed_count = models.IntegerField('失败', default=0)
    skipped_count = models.IntegerField('跳过', default=0)
    status = models.CharField('状态', max_length=20, choices=Status.choices, default=Status.SUCCESS)
    created_at = models.DateTimeField('导入时间', auto_now_add=True)

    class Meta:
        verbose_name = '导入记录'
        verbose_name_plural = '导入记录'
        ordering = ['-created_at']

    def __str__(self):
        return self.filename


class IntegrationConfig(models.Model):
    class Mode(models.TextChoices):
        REALTIME = 'realtime', '实时同步'
        BATCH = 'batch', '定时批量'

    class Status(models.TextChoices):
        NORMAL = 'normal', '正常'
        ERROR = 'error', '异常'
        DISABLED = 'disabled', '未启用'

    name = models.CharField('平台名称', max_length=100)
    target = models.CharField('对接对象', max_length=100, blank=True)
    endpoint = models.CharField('接口地址', max_length=300, blank=True)
    auth_type = models.CharField('认证方式', max_length=50, blank=True)
    sync_mode = models.CharField('同步方式', max_length=20, choices=Mode.choices, default=Mode.BATCH)
    enabled = models.BooleanField('启用', default=True)
    status = models.CharField('状态', max_length=20, choices=Status.choices, default=Status.NORMAL)
    last_sync_at = models.DateTimeField('最近同步', null=True, blank=True)

    class Meta:
        verbose_name = '对接配置'
        verbose_name_plural = '对接配置'
        ordering = ['-id']

    def __str__(self):
        return self.name


class GeneratedReport(models.Model):
    class Format(models.TextChoices):
        PDF = 'pdf', 'PDF'
        EXCEL = 'excel', 'Excel'
        CSV = 'csv', 'CSV'

    name = models.CharField('报表名称', max_length=100)
    report_type = models.CharField('报表类型', max_length=50)
    period = models.CharField('统计周期', max_length=50, blank=True)
    file_format = models.CharField('格式', max_length=10, choices=Format.choices, default=Format.EXCEL)
    status = models.CharField('状态', max_length=20, default='已生成')
    created_by = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, verbose_name='生成人')
    created_at = models.DateTimeField('生成时间', auto_now_add=True)

    class Meta:
        verbose_name = '统计报表'
        verbose_name_plural = '统计报表'
        ordering = ['-created_at']

    def __str__(self):
        return self.name
