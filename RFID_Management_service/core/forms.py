from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import (
    Device,
    Enterprise,
    IntegrationConfig,
    PrintDispatch,
    PrintTemplate,
    ProductType,
    User,
    Warehouse,
)


class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            widget = field.widget
            if isinstance(widget, (forms.CheckboxInput,)):
                widget.attrs.setdefault('class', 'checkbox')
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault('class', 'form-control')
            else:
                widget.attrs.setdefault('class', 'form-control')
            if field.required:
                widget.attrs.setdefault('placeholder', f'请输入{field.label}')


class DeviceForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Device
        fields = [
            'device_id', 'name', 'device_type', 'enterprise', 'factory',
            'location', 'status', 'firmware_version', 'ip_address', 'installed_at',
        ]
        widgets = {
            'installed_at': forms.DateInput(attrs={'type': 'date'}),
        }


class PrintTemplateForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = PrintTemplate
        fields = [
            'name', 'product_type', 'enterprise', 'manufacturer', 'license_no',
            'package_method', 'quantity',
        ]


class PrintDispatchForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = PrintDispatch
        fields = ['template', 'factory_name', 'summary', 'status']


class EnterpriseForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Enterprise
        fields = ['name', 'license_no', 'enterprise_type', 'address', 'contact', 'phone']


class WarehouseForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Warehouse
        fields = ['name', 'enterprise', 'address', 'capacity', 'longitude', 'latitude']


class ProductTypeForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = ProductType
        fields = ['name', 'spec', 'category']


class IntegrationConfigForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = IntegrationConfig
        fields = ['name', 'target', 'endpoint', 'auth_type', 'sync_mode', 'enabled', 'status']


class UserCreateForm(StyledFormMixin, UserCreationForm):
    class Meta:
        model = User
        fields = ['username', 'password1', 'password2', 'role', 'enterprise', 'phone', 'is_active']


class ImportUploadForm(StyledFormMixin, forms.Form):
    duplicate_strategy = forms.ChoiceField(
        label='重复处理策略',
        choices=[('skip', '跳过重复'), ('update', '覆盖更新'), ('new', '仅导入新数据')],
        initial='skip',
    )
    data_file = forms.FileField(label='Excel 数据文件')


class LoginForm(forms.Form):
    username = forms.CharField(
        label='账号', widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': '请输入账号'})
    )
    password = forms.CharField(
        label='密码', widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': '请输入密码'})
    )
