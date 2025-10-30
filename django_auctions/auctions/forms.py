
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from decimal import Decimal
from .models import Auction, Bid, Comment


class AuctionForm(forms.ModelForm):
    """Form for creating and updating auctions"""
    
    start_time = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={
            'type': 'datetime-local',
            'class': 'form-control'
        }),
        help_text="When the auction starts"
    )
    
    end_time = forms.DateTimeField(
        widget=forms.DateTimeInput(attrs={
            'type': 'datetime-local',
            'class': 'form-control'
        }),
        help_text="When the auction ends"
    )
    
    class Meta:
        model = Auction
        fields = ('title', 'description', 'category', 'image', 'starting_bid', 'reserve_price', 'start_time', 'end_time')
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Enter auction title'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 6,
                'placeholder': 'Detailed description of the item'
            }),
            'category': forms.Select(attrs={'class': 'form-control'}),
            'image': forms.FileInput(attrs={'class': 'form-control'}),
            'starting_bid': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': '0.00',
                'step': '0.01',
                'min': '0.01'
            }),
            'reserve_price': forms.NumberInput(attrs={
                'class': 'form-control',
                'placeholder': '0.00 (optional)',
                'step': '0.01',
                'min': '0.01'
            }),
        }
    
    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')
        starting_bid = cleaned_data.get('starting_bid')
        reserve_price = cleaned_data.get('reserve_price')
        
        # Validate time range
        if start_time and end_time:
            if end_time <= start_time:
                raise ValidationError({
                    'end_time': 'End time must be after start time.'
                })
            
            # Check if start time is not in the past (only for new auctions)
            if not self.instance.pk and start_time < timezone.now():
                raise ValidationError({
                    'start_time': 'Start time cannot be in the past.'
                })
            
            # Minimum auction duration (e.g., 1 hour)
            duration = end_time - start_time
            if duration.total_seconds() < 3600:
                raise ValidationError({
                    'end_time': 'Auction must run for at least 1 hour.'
                })
        
        # Validate reserve price
        if reserve_price and starting_bid:
            if reserve_price < starting_bid:
                raise ValidationError({
                    'reserve_price': 'Reserve price must be greater than or equal to starting bid.'
                })
        
        return cleaned_data


class BidForm(forms.ModelForm):
    """Form for placing bids"""
    
    amount = forms.DecimalField(
        max_digits=10,
        decimal_places=2,
        min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your bid amount',
            'step': '0.01',
            'min': '0.01'
        }),
        help_text="Enter an amount higher than the current bid"
    )
    
    class Meta:
        model = Bid
        fields = ('amount',)
    
    def __init__(self, *args, auction=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.auction = auction
        self.user = user
        
        if auction:
            # Set minimum bid amount
            min_bid = auction.current_bid + Decimal('0.01')
            self.fields['amount'].widget.attrs['min'] = str(min_bid)
            self.fields['amount'].min_value = min_bid
            self.fields['amount'].help_text = f"Minimum bid: ${min_bid}"
    
    def clean_amount(self):
        amount = self.cleaned_data.get('amount')
        
        if not self.auction:
            raise ValidationError("Auction not specified.")
        
        # Check if auction is active
        if not self.auction.is_active():
            raise ValidationError("This auction is not currently active.")
        
        # Check if bid is higher than current bid
        if amount <= self.auction.current_bid:
            raise ValidationError(
                f"Bid must be higher than the current bid of ${self.auction.current_bid}"
            )
        
        # Check if user is not the seller
        if self.user and self.user == self.auction.seller:
            raise ValidationError("You cannot bid on your own auction.")
        
        return amount
    
    def save(self, commit=True):
        bid = super().save(commit=False)
        bid.auction = self.auction
        bid.bidder = self.user
        
        if commit:
            bid.save()
        
        return bid


class CommentForm(forms.ModelForm):
    """Form for posting comments on auctions"""
    
    class Meta:
        model = Comment
        fields = ('content',)
        widgets = {
            'content': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Ask a question about this item...'
            }),
        }
        labels = {
            'content': 'Your question or comment'
        }
    
    def clean_content(self):
        content = self.cleaned_data.get('content')
        
        if len(content.strip()) < 5:
            raise ValidationError("Comment must be at least 5 characters long.")
        
        return content


class AuctionSearchForm(forms.Form):
    """Form for searching and filtering auctions"""
    
    q = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search auctions...'
        }),
        label='Search'
    )
    
    category = forms.ModelChoiceField(
        queryset=None,  # Set in __init__
        required=False,
        empty_label='All Categories',
        widget=forms.Select(attrs={'class': 'form-control'}),
        label='Category'
    )
    
    min_price = forms.DecimalField(
        required=False,
        min_value=Decimal('0.00'),
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Min price',
            'step': '0.01'
        }),
        label='Min Price'
    )
    
    max_price = forms.DecimalField(
        required=False,
        min_value=Decimal('0.00'),
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Max price',
            'step': '0.01'
        }),
        label='Max Price'
    )
    
    SORT_CHOICES = [
        ('-created_at', 'Newest First'),
        ('created_at', 'Oldest First'),
        ('end_time', 'Ending Soon'),
        ('current_bid', 'Price: Low to High'),
        ('-current_bid', 'Price: High to Low'),
    ]
    
    sort = forms.ChoiceField(
        choices=SORT_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-control'}),
        label='Sort By'
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from categories.models import Category
        self.fields['category'].queryset = Category.objects.filter(is_active=True)
    
    def clean(self):
        cleaned_data = super().clean()
        min_price = cleaned_data.get('min_price')
        max_price = cleaned_data.get('max_price')
        
        if min_price and max_price and min_price > max_price:
            raise ValidationError("Minimum price cannot be greater than maximum price.")
        
        return cleaned_data