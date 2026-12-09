from django.urls import path

from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.dashboard, name='dashboard'),
    path('bigscreen/', views.bigscreen, name='bigscreen'),
    path('devices/', views.devices, name='devices'),
    path('print/templates/', views.print_templates, name='print_templates'),
    path('print/dispatches/', views.print_dispatches, name='print_dispatches'),
    path('products/', views.products, name='products'),
    path('products/<str:epc>/', views.product_detail, name='product_detail'),
    path('statistics/', views.statistics, name='statistics'),
    path('reports/', views.reports, name='reports'),
    path('reports/<int:pk>/download/', views.report_download, name='report_download'),
    path('imports/', views.imports, name='imports'),
    path('imports/template/', views.import_template_download, name='import_template_download'),
    path('transport/', views.transport, name='transport'),
    path('alerts/', views.alerts, name='alerts'),
    path('settings/enterprises/', views.settings_enterprises, name='settings_enterprises'),
    path('settings/warehouses/', views.settings_warehouses, name='settings_warehouses'),
    path('settings/product-types/', views.settings_product_types, name='settings_product_types'),
    path('settings/users/', views.settings_users, name='settings_users'),
    path('settings/integrations/', views.settings_integrations, name='settings_integrations'),
]
