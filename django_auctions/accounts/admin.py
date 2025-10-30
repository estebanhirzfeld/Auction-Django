
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.html import format_html
from .models import User
from .forms import CustomUserCreationForm, CustomUserChangeForm


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Custom User admin with enhanced functionality"""
    
    add_form = CustomUserCreationForm
    form = CustomUserChangeForm
    model = User
    
    list_display = (
        'email', 'username', 'full_name', 'is_staff', 
        'active_auctions', 'auctions_won', 'date_joined'
    )
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'date_joined')
    search_fields = ('email', 'username', 'first_name', 'last_name')
    ordering = ('-date_joined',)
    
    fieldsets = (
        (None, {'fields': ('email', 'username', 'password')}),
        ('Personal Info', {
            'fields': ('first_name', 'last_name', 'phone', 'address', 'bio', 'avatar')
        }),
        ('Permissions', {
            'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions'),
            'classes': ('collapse',)
        }),
        ('Important Dates', {
            'fields': ('last_login', 'date_joined'),
            'classes': ('collapse',)
        }),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'username', 'password1', 'password2'),
        }),
    )
    
    readonly_fields = ('date_joined', 'last_login')
    
    def full_name(self, obj):
        """Display full name or username"""
        return obj.get_full_name() or obj.username
    full_name.short_description = 'Full Name'
    
    def active_auctions(self, obj):
        """Display count of active auctions"""
        count = obj.get_active_auctions_count()
        return format_html('<span style="color: green;">{}</span>', count)
    active_auctions.short_description = 'Active Auctions'
    
    def auctions_won(self, obj):
        """Display count of won auctions"""
        count = obj.get_won_auctions_count()
        return format_html('<span style="color: blue;">{}</span>', count)
    auctions_won.short_description = 'Auctions Won'
