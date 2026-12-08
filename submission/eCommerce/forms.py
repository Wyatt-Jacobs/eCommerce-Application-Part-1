from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import Store, Product, Review


class RegisterForm(forms.Form):
    ACCOUNT_TYPES = [('buyer', 'Buyer'), ('vendor', 'Vendor')]

    username = forms.CharField(max_length=150)
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput)
    password_conf = forms.CharField(widget=forms.PasswordInput, label='Confirm password')
    account_type = forms.ChoiceField(choices=ACCOUNT_TYPES, widget=forms.RadioSelect)

    def clean_username(self):
        username = self.cleaned_data['username']
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError('That username is already taken.')
        return username

    def clean_email(self):
        email = self.cleaned_data['email']
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with that email already exists.')
        return email

    def clean(self):
        cleaned = super().clean()
        password, conf = cleaned.get('password'), cleaned.get('password_conf')
        if password and conf and password != conf:
            self.add_error('password_conf', 'The passwords do not match.')
        elif password:
            # Enforces Django's password rules (min length, not too common, etc.)
            try:
                validate_password(password, User(username=cleaned.get('username', ''),
                                                 email=cleaned.get('email', '')))
            except ValidationError as e:
                self.add_error('password', e)
        return cleaned


class StoreForm(forms.ModelForm):
    class Meta:
        model = Store
        fields = ['name', 'description']


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['store', 'name', 'description', 'price', 'stock']

    def __init__(self, *args, vendor=None, **kwargs):
        super().__init__(*args, **kwargs)
        # A vendor may only put products in their own stores
        self.fields['store'].queryset = Store.objects.filter(vendor=vendor)

    def clean_price(self):
        price = self.cleaned_data['price']
        if price <= 0:
            raise ValidationError('Price must be greater than zero.')
        return price


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'comment']
