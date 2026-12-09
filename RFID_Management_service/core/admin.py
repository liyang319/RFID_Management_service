from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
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


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('平台信息', {'fields': ('role', 'enterprise', 'phone')}),
    )
    list_display = ('username', 'role', 'enterprise', 'is_staff', 'is_active')
    list_filter = ('role', 'is_staff', 'is_active')


admin.site.register(Enterprise)
admin.site.register(Factory)
admin.site.register(Warehouse)
admin.site.register(ProductType)
admin.site.register(Device)
admin.site.register(PrintTemplate)
admin.site.register(PrintDispatch)
admin.site.register(Product)
admin.site.register(LifecycleEvent)
admin.site.register(TransportRecord)
admin.site.register(Alert)
admin.site.register(ImportRecord)
admin.site.register(IntegrationConfig)
admin.site.register(GeneratedReport)

admin.site.site_header = '民用爆炸品企业服务管理平台'
admin.site.site_title = '民爆企业服务平台'
admin.site.index_title = '平台管理后台'
