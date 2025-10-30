
from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from django.db.models import Count, Q
from .models import Auction, Bid, Watchlist, Comment


class BidInline(admin.TabularInline):
    """Inline admin for bids within auction admin"""
    model = Bid
    extra = 0
    readonly_fields = ('bidder', 'amount', 'created_at')
    can_delete = False
    
    def has_add_permission(self, request, obj=None):
        return False


class CommentInline(admin.StackedInline):
    """Inline admin for comments within auction admin"""
    model = Comment
    extra = 0
    readonly_fields = ('user', 'created_at')
    fields = ('user', 'content', 'is_active', 'created_at')


@admin.register(Auction)
class AuctionAdmin(admin.ModelAdmin):
    """Admin interface for Auction model"""
    
    list_display = (
        'title', 'seller', 'category', 'status_badge', 'current_bid_display',
        'bid_count', 'time_status', 'created_at'
    )
    list_filter = (
        'status', 'category', 'created_at', 'start_time', 'end_time'
    )
    search_fields = ('title', 'description', 'seller__username', 'seller__email')
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = (
        'slug', 'current_bid', 'views_count', 'created_at', 
        'updated_at', 'winner'
    )
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('title', 'slug', 'description', 'image', 'category')
        }),
        ('Seller & Winner', {
            'fields': ('seller', 'winner')
        }),
        ('Pricing', {
            'fields': ('starting_bid', 'current_bid', 'reserve_price')
        }),
        ('Timing', {
            'fields': ('start_time', 'end_time', 'status')
        }),
        ('Statistics', {
            'fields': ('views_count',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    inlines = [BidInline, CommentInline]
    
    actions = ['activate_auctions', 'close_auctions', 'cancel_auctions']
    
    date_hierarchy = 'created_at'
    
    def get_queryset(self, request):
        """Optimize queries with select_related and annotate"""
        qs = super().get_queryset(request)
        return qs.select_related('seller', 'category', 'winner').annotate(
            bid_count=Count('bids')
        )
    
    def status_badge(self, obj):
        """Display colored status badge"""
        colors = {
            'draft': 'gray',
            'active': 'green',
            'closed': 'red',
            'cancelled': 'orange'
        }
        color = colors.get(obj.status, 'gray')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; '
            'border-radius: 3px; font-weight: bold;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Status'
    status_badge.admin_order_field = 'status'
    
    def current_bid_display(self, obj):
        """Display current bid with formatting"""
        return format_html(
            '<span style="color: green; font-weight: bold;">${}</span>',
            obj.current_bid
        )
    current_bid_display.short_description = 'Current Bid'
    current_bid_display.admin_order_field = 'current_bid'
    
    def bid_count(self, obj):
        """Display number of bids"""
        return obj.bid_count
    bid_count.short_description = 'Bids'
    bid_count.admin_order_field = 'bid_count'
    
    def time_status(self, obj):
        """Display auction time status"""
        now = timezone.now()
        
        if obj.status == 'draft':
            return format_html('<span style="color: gray;">Draft</span>')
        elif now < obj.start_time:
            return format_html('<span style="color: blue;">Starts soon</span>')
        elif obj.is_active():
            remaining = obj.time_remaining()
            hours = remaining.total_seconds() / 3600
            if hours < 24:
                return format_html('<span style="color: red;">Ending soon!</span>')
            return format_html('<span style="color: green;">Active</span>')
        else:
            return format_html('<span style="color: gray;">Ended</span>')
    time_status.short_description = 'Time Status'
    
    def activate_auctions(self, request, queryset):
        """Bulk activate auctions"""
        updated = queryset.filter(status='draft').update(status='active')
        self.message_user(request, f'{updated} auctions activated.')
    activate_auctions.short_description = 'Activate selected auctions'
    
    def close_auctions(self, request, queryset):
        """Bulk close auctions"""
        count = 0
        for auction in queryset.filter(status='active'):
            auction.close_auction()
            count += 1
        self.message_user(request, f'{count} auctions closed.')
    close_auctions.short_description = 'Close selected auctions'
    
    def cancel_auctions(self, request, queryset):
        """Bulk cancel auctions"""
        updated = queryset.exclude(status='closed').update(status='cancelled')
        self.message_user(request, f'{updated} auctions cancelled.')
    cancel_auctions.short_description = 'Cancel selected auctions'


@admin.register(Bid)
class BidAdmin(admin.ModelAdmin):
    """Admin interface for Bid model"""
    
    list_display = (
        'id', 'auction_title', 'bidder', 'amount_display', 
        'is_winning', 'created_at'
    )
    list_filter = ('created_at', 'auction__status')
    search_fields = (
        'auction__title', 'bidder__username', 
        'bidder__email', 'amount'
    )
    readonly_fields = ('auction', 'bidder', 'amount', 'created_at')
    ordering = ('-created_at',)
    
    date_hierarchy = 'created_at'
    
    def get_queryset(self, request):
        """Optimize queries"""
        qs = super().get_queryset(request)
        return qs.select_related('auction', 'bidder')
    
    def auction_title(self, obj):
        """Display auction title with link"""
        return format_html(
            '<a href="/admin/auctions/auction/{}/change/">{}</a>',
            obj.auction.id, obj.auction.title
        )
    auction_title.short_description = 'Auction'
    
    def amount_display(self, obj):
        """Display amount with formatting"""
        return format_html(
            '<span style="color: green; font-weight: bold;">${}</span>',
            obj.amount
        )
    amount_display.short_description = 'Amount'
    amount_display.admin_order_field = 'amount'
    
    def is_winning(self, obj):
        """Show if this is the winning bid"""
        if obj.auction.current_bid == obj.amount:
            return format_html('<span style="color: green;">✓ Winning</span>')
        return format_html('<span style="color: gray;">-</span>')
    is_winning.short_description = 'Status'
    
    def has_add_permission(self, request):
        """Disable adding bids through admin"""
        return False
    
    def has_delete_permission(self, request, obj=None):
        """Disable deleting bids through admin"""
        return False


@admin.register(Watchlist)
class WatchlistAdmin(admin.ModelAdmin):
    """Admin interface for Watchlist model"""
    
    list_display = ('user', 'auction', 'auction_status', 'added_at')
    list_filter = ('added_at', 'auction__status')
    search_fields = ('user__username', 'user__email', 'auction__title')
    readonly_fields = ('user', 'auction', 'added_at')
    ordering = ('-added_at',)
    
    date_hierarchy = 'added_at'
    
    def get_queryset(self, request):
        """Optimize queries"""
        qs = super().get_queryset(request)
        return qs.select_related('user', 'auction')
    
    def auction_status(self, obj):
        """Display auction status"""
        colors = {
            'draft': 'gray',
            'active': 'green',
            'closed': 'red',
            'cancelled': 'orange'
        }
        color = colors.get(obj.auction.status, 'gray')
        return format_html(
            '<span style="color: {};">{}</span>',
            color, obj.auction.get_status_display()
        )
    auction_status.short_description = 'Auction Status'


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    """Admin interface for Comment model"""
    
    list_display = (
        'id', 'auction_title', 'user', 'content_preview', 
        'is_reply', 'is_active', 'created_at'
    )
    list_filter = ('is_active', 'created_at')
    search_fields = ('content', 'user__username', 'auction__title')
    readonly_fields = ('user', 'auction', 'parent', 'created_at', 'updated_at')
    
    fieldsets = (
        (None, {
            'fields': ('auction', 'user', 'content', 'parent')
        }),
        ('Moderation', {
            'fields': ('is_active',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    date_hierarchy = 'created_at'
    
    actions = ['activate_comments', 'deactivate_comments']
    
    def get_queryset(self, request):
        """Optimize queries"""
        qs = super().get_queryset(request)
        return qs.select_related('auction', 'user', 'parent')
    
    def auction_title(self, obj):
        """Display auction title"""
        return obj.auction.title
    auction_title.short_description = 'Auction'
    
    def content_preview(self, obj):
        """Display content preview"""
        if len(obj.content) > 50:
            return obj.content[:50] + '...'
        return obj.content
    content_preview.short_description = 'Content'
    
    def is_reply(self, obj):
        """Show if this is a reply"""
        if obj.parent:
            return format_html('<span style="color: blue;">↳ Reply</span>')
        return '-'
    is_reply.short_description = 'Type'
    
    def activate_comments(self, request, queryset):
        """Bulk activate comments"""
        updated = queryset.update(is_active=True)
        self.message_user(request, f'{updated} comments activated.')
    activate_comments.short_description = 'Activate selected comments'
    
    def deactivate_comments(self, request, queryset):
        """Bulk deactivate comments"""
        updated = queryset.update(is_active=False)
        self.message_user(request, f'{updated} comments deactivated.')
    deactivate_comments.short_description = 'Deactivate selected comments'
