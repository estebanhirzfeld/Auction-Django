from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.utils import timezone
from decimal import Decimal


class Auction(models.Model):
    """
    Main Auction model representing an auction listing.
    """
    STATUS_CHOICES = [
        ('draft', 'Draft'),
        ('active', 'Active'),
        ('closed', 'Closed'),
        ('cancelled', 'Cancelled'),
    ]
    
    # Relationships
    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='auctions_created'
    )
    category = models.ForeignKey(
        'categories.Category',
        on_delete=models.SET_NULL,
        null=True,
        related_name='auctions'
    )
    winner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='won_auctions'
    )
    
    # Auction Details
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=250, unique=True, blank=True)
    description = models.TextField()
    image = models.ImageField(upload_to='auctions/', blank=True, null=True)
    
    # Pricing
    starting_bid = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    current_bid = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00')
    )
    reserve_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Minimum price for the auction to be valid"
    )
    
    # Timing
    start_time = models.DateTimeField()
    end_time = models.DateTimeField()
    
    # Status
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='draft'
    )
    
    # Metadata
    views_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'auctions'
        verbose_name = 'Auction'
        verbose_name_plural = 'Auctions'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'end_time']),
            models.Index(fields=['seller', 'status']),
            models.Index(fields=['category', 'status']),
        ]
    
    def __str__(self):
        return self.title
    
    def save(self, *args, **kwargs):
        """Auto-generate slug and set initial current_bid"""
        if not self.slug:
            from django.utils.text import slugify
            base_slug = slugify(self.title)
            slug = base_slug
            counter = 1
            while Auction.objects.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        
        # Set current_bid to starting_bid if no bids yet
        if not self.current_bid or self.current_bid == 0:
            self.current_bid = self.starting_bid
        
        super().save(*args, **kwargs)
    
    def is_active(self):
        """Check if auction is currently active"""
        now = timezone.now()
        return (
            self.status == 'active' and
            self.start_time <= now <= self.end_time
        )
    
    def time_remaining(self):
        """Return time remaining in auction"""
        if not self.is_active():
            return None
        return self.end_time - timezone.now()
    
    def get_highest_bid(self):
        """Return the highest bid object"""
        return self.bids.order_by('-amount').first()
    
    def get_bid_count(self):
        """Return total number of bids"""
        return self.bids.count()
    
    def has_reserve_met(self):
        """Check if reserve price is met"""
        if not self.reserve_price:
            return True
        return self.current_bid >= self.reserve_price
    
    def close_auction(self):
        """Close the auction and determine winner"""
        self.status = 'closed'
        highest_bid = self.get_highest_bid()
        
        if highest_bid and self.has_reserve_met():
            self.winner = highest_bid.bidder
        
        self.save()


class Bid(models.Model):
    """
    Bid model representing a bid placed on an auction.
    """
    auction = models.ForeignKey(
        Auction,
        on_delete=models.CASCADE,
        related_name='bids'
    )
    bidder = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bids_placed'
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))]
    )
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'bids'
        verbose_name = 'Bid'
        verbose_name_plural = 'Bids'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['auction', '-amount']),
            models.Index(fields=['bidder', '-created_at']),
        ]
    
    def __str__(self):
        return f"{self.bidder.username} - ${self.amount} on {self.auction.title}"
    
    def save(self, *args, **kwargs):
        """Update auction's current_bid when bid is placed"""
        is_new = self.pk is None
        super().save(*args, **kwargs)
        
        if is_new:
            # Update auction's current bid
            self.auction.current_bid = self.amount
            self.auction.save(update_fields=['current_bid'])
    
    def clean(self):
        """Validate bid before saving"""
        from django.core.exceptions import ValidationError
        
        # Check if auction is active
        if not self.auction.is_active():
            raise ValidationError("Cannot bid on inactive auction.")
        
        # Check if bidder is not the seller
        if self.bidder == self.auction.seller:
            raise ValidationError("Seller cannot bid on their own auction.")
        
        # Check if bid amount is higher than current bid
        if self.amount <= self.auction.current_bid:
            raise ValidationError(
                f"Bid must be higher than current bid of ${self.auction.current_bid}"
            )


class Watchlist(models.Model):
    """
    Watchlist model for users to track auctions they're interested in.
    """
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='watchlist_items'
    )
    auction = models.ForeignKey(
        Auction,
        on_delete=models.CASCADE,
        related_name='watchers'
    )
    added_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        db_table = 'watchlist'
        verbose_name = 'Watchlist Item'
        verbose_name_plural = 'Watchlist Items'
        unique_together = ['user', 'auction']
        ordering = ['-added_at']
        indexes = [
            models.Index(fields=['user', '-added_at']),
        ]
    
    def __str__(self):
        return f"{self.user.username} watching {self.auction.title}"


class Comment(models.Model):
    """
    Comment model for users to ask questions about auctions.
    """
    auction = models.ForeignKey(
        Auction,
        on_delete=models.CASCADE,
        related_name='comments'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='comments'
    )
    content = models.TextField()
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='replies'
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = 'comments'
        verbose_name = 'Comment'
        verbose_name_plural = 'Comments'
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['auction', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.user.username} on {self.auction.title}"