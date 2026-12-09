import random
from datetime import datetime, timedelta, time

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from core.models import (
    Alert,
    Device,
    Enterprise,
    Factory,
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

random.seed(42)

CHAINS = {
    'produced': ['produced'],
    'stored': ['produced', 'stored'],
    'shipped': ['produced', 'stored', 'shipped'],
    'transporting': ['produced', 'stored', 'shipped', 'transporting'],
    'sold': ['produced', 'stored', 'shipped', 'transporting', 'sold'],
    'used_blast': ['produced', 'stored', 'shipped', 'transporting', 'used_blast'],
    'used_research': ['produced', 'stored', 'shipped', 'used_research'],
    'abnormal': ['produced', 'abnormal'],
}

DESCRIPTIONS = {
    'produced': '产线通道机完成标签写入与读取校验',
    'stored': '廊机检测到入库方向，产品完成入库',
    'shipped': '廊机检测到出库方向，产品完成出库',
    'transporting': '运输任务开始，车辆处于在途状态',
    'sold': '销售企业确认销售并上报',
    'used_blast': '爆破作业现场登记使用',
    'used_research': '靶检实验数据上报',
    'abnormal': '标签写入校验失败，触发异常告警',
}

SOURCES = {
    'produced': '产线通道机',
    'stored': '廊机',
    'shipped': '廊机',
    'transporting': '手持设备',
    'sold': 'Web端',
    'used_blast': '手持设备',
    'used_research': '科研接口',
    'abnormal': '平台校验',
}


def hex_epc():
    return 'E280' + ''.join(random.choice('0123456789ABCDEF') for _ in range(24))


class Command(BaseCommand):
    help = '生成民用爆炸品企业服务管理平台的演示数据'

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.now()
        tz = timezone.get_current_timezone()

        self.stdout.write('清理旧数据...')
        for model in [LifecycleEvent, Product, Alert, PrintDispatch, PrintTemplate,
                      Device, TransportRecord, ImportRecord, IntegrationConfig,
                      GeneratedReport, Warehouse, Factory, ProductType, Enterprise, User]:
            model.objects.all().delete()

        # ---------------------------------------------------------- 企业
        producer = Enterprise.objects.create(
            name='山西江阳兴安民爆器材有限公司', license_no='MB140',
            enterprise_type=Enterprise.Type.PRODUCER, address='山西省太原市尖草坪区阳曲镇',
            contact='李国强', phone='0351-8888666',
        )
        seller = Enterprise.objects.create(
            name='河北民爆器材销售有限公司', license_no='XS20240002',
            enterprise_type=Enterprise.Type.SELLER, address='河北省石家庄市裕华区',
            contact='王海涛', phone='0311-6666888',
        )
        blaster = Enterprise.objects.create(
            name='京诚爆破工程有限公司', license_no='BP20240003',
            enterprise_type=Enterprise.Type.BLASTER, address='北京市房山区',
            contact='张建军', phone='010-8866123',
        )
        research = Enterprise.objects.create(
            name='北方火工品研究院', license_no='KY20240004',
            enterprise_type=Enterprise.Type.RESEARCH, address='陕西省西安市雁塔区',
            contact='刘志远', phone='029-8899001',
        )

        factory1 = Factory.objects.create(enterprise=producer, name='一车间 1 号产线', code='L01')
        factory2 = Factory.objects.create(enterprise=producer, name='二车间 2 号产线', code='L02')

        # ---------------------------------------------------------- 仓库
        warehouse1 = Warehouse.objects.create(
            name='一号成品库', enterprise=producer, address='厂区西侧',
            capacity=5000, longitude=112.5487, latitude=37.9021,
        )
        warehouse2 = Warehouse.objects.create(
            name='二号危险品库', enterprise=producer, address='厂区北侧',
            capacity=3000, longitude=112.5512, latitude=37.9055,
        )
        warehouse3 = Warehouse.objects.create(
            name='销售周转库', enterprise=seller, address='石家庄裕华区',
            capacity=2000, longitude=114.5149, latitude=38.0428,
        )

        # ---------------------------------------------------------- 产品类型
        pt_emulsion = ProductType.objects.create(name='乳化炸药', spec='Φ32mm×200g', category='工业炸药')
        pt_sticky = ProductType.objects.create(name='粘性炸药', spec='Φ25mm×300g', category='工业炸药')
        pt_detonator = ProductType.objects.create(name='起爆具', spec='25L', category='起爆器材')
        pt_seismic_high = ProductType.objects.create(name='高爆速震源药柱', spec='40L', category='震源药柱')
        pt_seismic_dense = ProductType.objects.create(name='高密度震源药柱', spec='24L', category='震源药柱')
        product_types = [pt_emulsion, pt_sticky, pt_detonator, pt_seismic_high, pt_seismic_dense]

        # ---------------------------------------------------------- 用户
        admin = User.objects.create_superuser(
            username='admin', password='admin123', role=User.Role.ADMIN,
            email='admin@rfid-platform.local', first_name='平台管理员',
        )
        enterprise_user = User.objects.create_user(
            username='qiye', password='demo1234', role=User.Role.ENTERPRISE,
            enterprise=producer, first_name='李国强', phone='0351-8888666',
        )
        supervisor = User.objects.create_user(
            username='jianguan', password='demo1234', role=User.Role.SUPERVISOR,
            first_name='省厅监管员', phone='0351-1234567',
        )

        # ---------------------------------------------------------- 设备
        devices = []
        device_seed = [
            ('DEV-CH-001', '一车间产线通道机 A', Device.Type.CHANNEL, producer, factory1, '一车间末端', Device.Status.ONLINE, '2.3.1', '192.168.3.81', 0),
            ('DEV-CH-002', '二车间产线通道机 B', Device.Type.CHANNEL, producer, factory2, '二车间末端', Device.Status.ONLINE, '2.3.1', '192.168.3.82', 1),
            ('DEV-GT-001', '一号成品库廊机', Device.Type.GATE, producer, None, '一号成品库门廊', Device.Status.ONLINE, '1.8.4', '192.168.3.91', 0),
            ('DEV-GT-002', '二号危险品库廊机', Device.Type.GATE, producer, None, '二号危险品库门廊', Device.Status.OFFLINE, '1.8.2', '192.168.3.92', 140),
            ('DEV-GT-003', '销售周转库廊机', Device.Type.GATE, seller, None, '销售周转库门廊', Device.Status.ONLINE, '1.8.4', '192.168.4.11', 2),
            ('DEV-HH-001', '销售现场手持终端 01', Device.Type.HANDHELD, seller, None, '石家庄销售网点', Device.Status.ONLINE, '3.0.6', '10.20.1.31', 0),
            ('DEV-HH-002', '爆破现场手持终端 02', Device.Type.HANDHELD, blaster, None, '房山爆破作业区', Device.Status.ONLINE, '3.0.6', '10.20.1.32', 1),
            ('DEV-HH-003', '运输车载终端 03', Device.Type.HANDHELD, producer, None, '运输车辆', Device.Status.OFFLINE, '2.9.8', '10.20.1.33', 65),
            ('DEV-SC-001', '监控中心数据大屏', Device.Type.SCREEN, producer, None, '监控中心', Device.Status.ONLINE, '1.2.0', '192.168.3.10', 0),
        ]
        for device_id, name, dtype, ent, fac, location, status, fw, ip, offline_min in device_seed:
            heartbeat = now if status == Device.Status.ONLINE else now - timedelta(minutes=offline_min or 30)
            devices.append(Device.objects.create(
                device_id=device_id, name=name, device_type=dtype, enterprise=ent,
                factory=fac, location=location, status=status, firmware_version=fw,
                ip_address=ip, last_heartbeat=heartbeat,
                installed_at=(now - timedelta(days=random.randint(90, 400))).date(),
            ))

        # ---------------------------------------------------------- 打印模板 & 下发
        templates = []
        template_seed = [
            ('乳化炸药标准打印模板', pt_emulsion, '箱装', 24),
            ('粘性炸药产线模板', pt_sticky, '袋装', 30),
            ('震源药柱专用模板', pt_seismic_high, '箱装', 40),
        ]
        for name, pt, package, qty in template_seed:
            templates.append(PrintTemplate.objects.create(
                name=name, product_type=pt, enterprise=producer,
                manufacturer=producer.name, license_no=producer.license_no,
                package_method=package, quantity=qty,
                content={
                    'product_name': pt.name, 'package_spec': pt.spec,
                    'manufacturer': producer.name, 'license_number': producer.license_no,
                    'production_date': '{date}', 'batch_number': '{batch}',
                    'package_method': package, 'quantity': qty,
                },
            ))

        dispatch_seed = [
            (templates[0], '一车间 1 号产线', '乳化炸药 / 箱装 / 24', 'success', 1),
            (templates[1], '二车间 2 号产线', '粘性炸药 / 袋装 / 30', 'success', 2),
            (templates[2], '一车间 1 号产线', '震源药柱 / 箱装 / 40', 'pending', 0),
            (templates[0], '一车间 1 号产线', '乳化炸药 / 箱装 / 24', 'success', 4),
            (templates[1], '二车间 2 号产线', '粘性炸药 / 袋装 / 30', 'failed', 6),
        ]
        for tpl, factory_name, summary, status, days_ago in dispatch_seed:
            d = PrintDispatch.objects.create(
                template=tpl, factory_name=factory_name, summary=summary,
                operator=enterprise_user, status=status,
            )
            PrintDispatch.objects.filter(pk=d.pk).update(created_at=now - timedelta(days=days_ago, hours=random.randint(0, 8)))

        # ---------------------------------------------------------- 产品
        target_choices = ['produced', 'stored', 'shipped', 'transporting',
                          'sold', 'used_blast', 'used_research', 'abnormal']
        target_weights = [30, 16, 14, 12, 10, 8, 5, 5]
        locations = {
            'produced': f'{producer.address} 一车间',
            'stored': warehouse1.name,
            'shipped': f'{warehouse1.name} 出库口',
            'transporting': '京港澳高速在途路段',
            'sold': f'{seller.name} 周转库',
            'used_blast': '房山区爆破作业现场',
            'used_research': '北方火工品研究院试验场',
            'abnormal': '一车间产线通道机',
        }
        used_epcs = set()
        products = []
        for i in range(180):
            target = random.choices(target_choices, weights=target_weights, k=1)[0]
            chain = CHAINS[target]

            days_ago = min(int(random.expovariate(1 / 42.0)), 150)
            production_date = (now - timedelta(days=days_ago)).date()
            start_hour = random.randint(8, 11)
            t = timezone.make_aware(
                datetime.combine(production_date, time(start_hour, random.randint(0, 59))), tz
            )

            events = []
            current_t = t
            for index, status in enumerate(chain):
                if index > 0:
                    current_t = current_t + timedelta(hours=random.randint(3, 40))
                if current_t >= now:
                    current_t = now - timedelta(minutes=(len(chain) - index) * 5 + random.randint(0, 4))
                loc = locations[status]
                detail = {
                    'status': status,
                    'device': random.choice(['DEV-CH-001', 'DEV-GT-001', 'DEV-HH-001']),
                }
                if status == 'produced':
                    detail['write_verified'] = target != 'abnormal'
                events.append((status, current_t, loc, detail))

            epc = hex_epc()
            while epc in used_epcs:
                epc = hex_epc()
            used_epcs.add(epc)

            pt = random.choice(product_types)
            product = Product.objects.create(
                epc=epc,
                tid='E280' + ''.join(random.choice('0123456789ABCDEF') for _ in range(16)),
                product_type=pt,
                spec=pt.spec,
                manufacturer=producer.name,
                license_no=producer.license_no,
                production_date=production_date,
                batch_number=f'BATCH-{production_date:%Y%m%d}-{i % 17 + 1:03d}',
                package_method=random.choice(['箱装', '袋装']),
                quantity=random.choice([12, 24, 30, 40]),
                status=chain[-1],
                enterprise=producer,
                longitude=round(random.uniform(112.45, 112.65), 4),
                latitude=round(random.uniform(37.80, 37.98), 4),
                status_time=events[-1][1],
            )
            for status, occurred_at, loc, detail in events:
                LifecycleEvent.objects.create(
                    product=product,
                    status=status,
                    occurred_at=occurred_at,
                    location=loc,
                    longitude=round(random.uniform(112.45, 116.40), 4),
                    latitude=round(random.uniform(37.80, 39.98), 4),
                    source=SOURCES[status],
                    description=DESCRIPTIONS[status],
                    detail=detail,
                )
            products.append(product)

        # ---------------------------------------------------------- 运输任务
        transport_seed = [
            ('TR-20261208-01', '晋A·8F236', '赵师傅', '太原·尖草坪', '石家庄·裕华区', TransportRecord.Status.ON_WAY, 62, 480),
            ('TR-20261208-02', '晋A·6D901', '钱师傅', '太原·尖草坪', '北京·房山区', TransportRecord.Status.ON_WAY, 78, 360),
            ('TR-20261207-03', '冀A·3C552', '孙师傅', '石家庄·裕华区', '邯郸·丛台区', TransportRecord.Status.ARRIVED, 0, 240),
            ('TR-20261209-04', '晋A·1B778', '李师傅', '太原·尖草坪', '西安·雁塔区', TransportRecord.Status.ON_WAY, 85, 600),
            ('TR-20261209-05', '晋A·9H410', '周师傅', '太原·尖草坪', '郑州·金水区', TransportRecord.Status.ABNORMAL, 0, 300),
            ('TR-20261206-06', '冀A·7K123', '吴师傅', '石家庄·裕华区', '保定·竞秀区', TransportRecord.Status.DEPARTED, 41, 120),
        ]
        for tid, plate, driver, dep, dest, status, speed, count in transport_seed:
            record = TransportRecord.objects.create(
                transport_id=tid, vehicle_plate=plate, driver_name=driver,
                departure=dep, destination=dest, status=status, speed=speed,
                longitude=round(random.uniform(112.5, 116.4), 4),
                latitude=round(random.uniform(37.9, 40.0), 4),
                product_count=count,
            )
            TransportRecord.objects.filter(pk=record.pk).update(
                updated_at=now - timedelta(minutes=random.randint(2, 120))
            )

        # ---------------------------------------------------------- 告警
        alert_seed = [
            ('write_fail', 'high', '标签写入校验失败', '一车间产线通道机检测到 3 个标签 USER 区写入校验不通过', 'open'),
            ('verify_fail', 'high', '标签校验通过率低于阈值', '二车间本批次标签校验通过率为 92.4%，低于 98% 阈值', 'open'),
            ('count_mismatch', 'medium', '标签数量与条码数量不一致', '一号成品库入库时标签 24 个、条码 23 个', 'confirmed'),
            ('device_offline', 'high', '设备离线告警', '二号危险品库廊机已连续 140 分钟未上报心跳', 'open'),
            ('route_deviation', 'high', '运输路线偏离', '运输任务 TR-20261209-05 偏离预设路线 12km', 'processing'),
            ('transport_timeout', 'medium', '运输超时停留', '运输任务 TR-20261202-06 非目的地停留超过 40 分钟', 'closed'),
            ('data_error', 'low', '数据字段异常', '手持终端上报记录缺少经纬度字段', 'confirmed'),
            ('sync_fail', 'high', '第三方同步失败', '向公安部管理平台同步生产数据返回 502', 'processing'),
            ('device_offline', 'medium', '设备离线告警', '运输车载终端 03 已离线 65 分钟', 'open'),
            ('write_fail', 'low', '标签读取重试', '廊机读取标签时发生一次重试，已自动恢复', 'closed'),
        ]
        for idx, (atype, level, title, content, status) in enumerate(alert_seed):
            alert = Alert.objects.create(
                alert_type=atype, level=level, title=title, content=content,
                device=random.choice(devices), product=random.choice(products),
                status=status,
            )
            handled = None
            if status != 'open':
                handled = now - timedelta(hours=random.randint(1, 48))
            updates = {'created_at': now - timedelta(hours=idx * 3 + random.randint(1, 6))}
            if handled:
                updates.update(handler='省厅监管员', handled_at=handled)
            Alert.objects.filter(pk=alert.pk).update(**updates)

        # ---------------------------------------------------------- 导入记录
        import_seed = [
            ('2026年历史产品数据.xlsx', 520, 498, 12, 10, ImportRecord.Status.PARTIAL, 20),
            ('乳化炸药产线导入_0921.xlsx', 320, 320, 0, 0, ImportRecord.Status.SUCCESS, 70),
            ('粘性炸药批次数据.xlsx', 180, 180, 0, 0, ImportRecord.Status.SUCCESS, 40),
            ('旧系统全量导出.xlsx', 1200, 1176, 18, 6, ImportRecord.Status.PARTIAL, 95),
        ]
        for filename, total, success, skipped, failed, status, days_ago in import_seed:
            record = ImportRecord.objects.create(
                filename=filename, operator=enterprise_user, total=total,
                success_count=success, skipped_count=skipped, failed_count=failed, status=status,
            )
            ImportRecord.objects.filter(pk=record.pk).update(
                created_at=now - timedelta(days=days_ago, hours=random.randint(0, 6))
            )

        # ---------------------------------------------------------- 对接配置
        IntegrationConfig.objects.create(
            name='公安部民爆物品管理平台', target='公安部',
            endpoint='https://ga-api.example.gov.cn/mbwpc/v2/report',
            auth_type='API Key + Token', sync_mode=IntegrationConfig.Mode.REALTIME,
            enabled=True, status=IntegrationConfig.Status.NORMAL,
            last_sync_at=now - timedelta(minutes=8),
        )
        IntegrationConfig.objects.create(
            name='省级民爆行业监管平台', target='省工信厅',
            endpoint='https://scjg.example.gov.cn/api/mbw/sync',
            auth_type='OAuth2.0', sync_mode=IntegrationConfig.Mode.BATCH,
            enabled=True, status=IntegrationConfig.Status.ERROR,
            last_sync_at=now - timedelta(hours=3),
        )
        IntegrationConfig.objects.create(
            name='企业 ERP / WMS 系统', target='在用 ERP',
            endpoint='https://erp.example.com/api/rfid',
            auth_type='Token', sync_mode=IntegrationConfig.Mode.BATCH,
            enabled=False, status=IntegrationConfig.Status.DISABLED,
            last_sync_at=now - timedelta(days=2),
        )

        # ---------------------------------------------------------- 报表
        report_seed = [
            ('2026年11月产品状态汇总报表', '产品状态汇总报表', '2026-11', 'excel'),
            ('产品流向追踪报表-12月', '产品流向追踪报表', '2026-12', 'pdf'),
            ('一号成品库库存快照', '库存快照报表', '2026-12-08', 'excel'),
            ('11月异常分析报表', '异常分析报表', '2026-11', 'csv'),
            ('企业生产使用统计-第四季度', '企业生产/销售/使用统计报表', '2026-Q4', 'excel'),
        ]
        for index, (name, rtype, period, fmt) in enumerate(report_seed):
            report = GeneratedReport.objects.create(
                name=name, report_type=rtype, period=period, file_format=fmt,
                created_by=admin if index % 2 == 0 else supervisor, status='已生成',
            )
            GeneratedReport.objects.filter(pk=report.pk).update(
                created_at=now - timedelta(days=index + 1, hours=random.randint(0, 4))
            )

        self.stdout.write(self.style.SUCCESS(
            f'演示数据生成完成：企业 4 家、设备 {len(devices)} 台、产品 {len(products)} 件、'
            f'打印模板 {len(templates)} 个'
        ))
        self.stdout.write(self.style.SUCCESS('登录账号：admin / admin123，qiye / demo1234，jianguan / demo1234'))
