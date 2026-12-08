import secrets
from datetime import timedelta
from decimal import Decimal
from functools import wraps
from hashlib import sha256

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User, Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage
from django.db import transaction
from django.http import HttpResponseRedirect
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import RegisterForm, StoreForm, ProductForm, ReviewForm
from .models import Store, Product, Order, OrderItem, Review, ResetToken


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def permission_required(*perms):
    """Redirect anonymous users to login; show a 403 page to users lacking permissions."""
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            if not all(request.user.has_perm(f'eCommerce.{p}') for p in perms):
                return render(request, 'eCommerce/error.html',
                              {'error': 'You do not have permission to do that.'}, status=403)
            return view(request, *args, **kwargs)
        return wrapper
    return decorator


def is_vendor(user):
    return user.groups.filter(name='Vendors').exists()


# ---------------------------------------------------------------------------
# Registration, login and logout
# ---------------------------------------------------------------------------
def home(request):
    return render(request, 'eCommerce/home.html')


def register_user(request):
    form = RegisterForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        data = form.cleaned_data
        user = User.objects.create_user(username=data['username'],
                                        password=data['password'],
                                        email=data['email'])
        # The group carries all the permissions for that role
        group_name = 'Vendors' if data['account_type'] == 'vendor' else 'Buyers'
        group, _ = Group.objects.get_or_create(name=group_name)
        user.groups.add(group)
        login(request, user)
        messages.success(request, f'Welcome, {user.username}! Your {group_name[:-1].lower()} account is ready.')
        return redirect('eCommerce:home')
    return render(request, 'eCommerce/register.html', {'form': form})


def login_user(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)    # user id is stored in the session; cart is kept
            request.session.set_expiry(60 * 60 * 8)   # session lasts 8 hours
            next_url = request.POST.get('next') or request.GET.get('next')
            if next_url and next_url.startswith('/') and not next_url.startswith('//'):
                return HttpResponseRedirect(next_url)
            return redirect('eCommerce:home')
        return render(request, 'eCommerce/login.html', {'error': 'Invalid credentials'})
    return render(request, 'eCommerce/login.html')


def logout_user(request):
    if request.user.is_authenticated:
        logout(request)     # clears the session (including the cart)
    return redirect('eCommerce:login')


# ---------------------------------------------------------------------------
# Stores (vendors)
# ---------------------------------------------------------------------------
@permission_required('view_store')
def store_list(request):
    stores = Store.objects.select_related('vendor')
    return render(request, 'eCommerce/store_list.html', {'stores': stores, 'title': 'All stores'})


@permission_required('view_store', 'add_store')
def my_stores(request):
    stores = Store.objects.filter(vendor=request.user)
    return render(request, 'eCommerce/store_list.html',
                  {'stores': stores, 'title': 'My stores', 'mine': True})


@permission_required('view_store')
def store_detail(request, pk):
    store = get_object_or_404(Store, pk=pk)
    return render(request, 'eCommerce/store_detail.html',
                  {'store': store, 'products': store.products.all(),
                   'owner': store.vendor == request.user})


@permission_required('add_store')
def create_store(request):
    form = StoreForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        store = form.save(commit=False)
        store.vendor = request.user
        store.save()
        messages.success(request, 'Store created.')
        return redirect('eCommerce:store_detail', pk=store.pk)
    return render(request, 'eCommerce/form.html', {'form': form, 'title': 'Create a store'})


@permission_required('change_store')
def edit_store(request, pk):
    store = get_object_or_404(Store, pk=pk, vendor=request.user)   # only the owner
    form = StoreForm(request.POST or None, instance=store)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Store updated.')
        return redirect('eCommerce:store_detail', pk=store.pk)
    return render(request, 'eCommerce/form.html', {'form': form, 'title': f'Edit {store.name}'})


@permission_required('delete_store')
def delete_store(request, pk):
    store = get_object_or_404(Store, pk=pk, vendor=request.user)
    if request.method == 'POST':
        store.delete()
        messages.success(request, 'Store removed.')
        return redirect('eCommerce:my_stores')
    return render(request, 'eCommerce/confirm_delete.html',
                  {'object': store, 'extra': 'All products in this store will also be deleted.'})


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------
@permission_required('view_product')
def product_list(request):
    products = Product.objects.select_related('store')
    return render(request, 'eCommerce/product_list.html', {'products': products})


@permission_required('view_product')
def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    context = {
        'product': product,
        'reviews': product.reviews.select_related('user'),
        'can_buy': request.user.has_perm('eCommerce.add_order'),
        'owner': product.store.vendor == request.user,
    }
    if request.user.has_perm('eCommerce.add_review'):
        existing = Review.objects.filter(product=product, user=request.user).first()
        context['review_form'] = ReviewForm(instance=existing)
    return render(request, 'eCommerce/product_detail.html', context)


@permission_required('add_product')
def add_product(request):
    form = ProductForm(request.POST or None, vendor=request.user)
    if request.method == 'POST' and form.is_valid():
        product = form.save()
        messages.success(request, 'Product added.')
        return redirect('eCommerce:product_detail', pk=product.pk)
    return render(request, 'eCommerce/form.html', {'form': form, 'title': 'Add a product'})


@permission_required('change_product')
def edit_product(request, pk):
    product = get_object_or_404(Product, pk=pk, store__vendor=request.user)
    form = ProductForm(request.POST or None, instance=product, vendor=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Product updated.')
        return redirect('eCommerce:product_detail', pk=product.pk)
    return render(request, 'eCommerce/form.html', {'form': form, 'title': f'Edit {product.name}'})


@permission_required('delete_product')
def delete_product(request, pk):
    product = get_object_or_404(Product, pk=pk, store__vendor=request.user)
    if request.method == 'POST':
        store_pk = product.store.pk
        product.delete()
        messages.success(request, 'Product removed.')
        return redirect('eCommerce:store_detail', pk=store_pk)
    return render(request, 'eCommerce/confirm_delete.html', {'object': product})


# ---------------------------------------------------------------------------
# Reviews (verified / unverified)
# ---------------------------------------------------------------------------
@permission_required('add_review')
@require_POST
def leave_review(request, pk):
    product = get_object_or_404(Product, pk=pk)
    existing = Review.objects.filter(product=product, user=request.user).first()
    form = ReviewForm(request.POST, instance=existing)
    if form.is_valid():
        review = form.save(commit=False)
        review.product = product
        review.user = request.user
        # Verified = this user has actually purchased the product
        review.verified = OrderItem.objects.filter(order__user=request.user,
                                                   product=product).exists()
        review.save()
        messages.success(request, 'Thanks for your review!')
    else:
        messages.error(request, 'Please give a rating between 1 and 5.')
    return redirect('eCommerce:product_detail', pk=pk)


# ---------------------------------------------------------------------------
# Cart (stored in the session as {product_id: quantity})
# ---------------------------------------------------------------------------
@permission_required('add_order')
@require_POST
def add_item_to_cart(request):
    item = request.POST.get('item')
    try:
        quantity = max(int(request.POST.get('quantity', 1)), 1)
    except ValueError:
        quantity = 1
    product = get_object_or_404(Product, pk=item)

    cart = request.session.get('cart', {})
    new_quantity = cart.get(str(product.pk), 0) + quantity
    if new_quantity > product.stock:
        messages.error(request, f'Only {product.stock} of "{product.name}" in stock.')
        return redirect('eCommerce:product_detail', pk=product.pk)

    cart[str(product.pk)] = new_quantity
    request.session['cart'] = cart
    request.session.modified = True      # make sure the session is saved
    messages.success(request, f'Added {quantity} x {product.name} to your cart.')
    return redirect('eCommerce:cart')


def retrieve_products(request):
    """Turn the session cart into a list of products with quantities and totals."""
    products = []
    cart = request.session.get('cart', {})
    for product_id, quantity in cart.items():
        try:
            product = Product.objects.get(pk=product_id)
        except Product.DoesNotExist:
            continue
        products.append({'product': product, 'quantity': quantity,
                         'total': product.price * quantity})
    return products


@permission_required('add_order')
def show_user_cart(request):
    cart = retrieve_products(request)
    total = sum((line['total'] for line in cart), Decimal('0.00'))
    return render(request, 'eCommerce/cart.html', {'cart': cart, 'total': total})


@permission_required('add_order')
@require_POST
def remove_from_cart(request, pk):
    cart = request.session.get('cart', {})
    if str(pk) in cart:
        del cart[str(pk)]
        request.session['cart'] = cart
        request.session.modified = True
    return redirect('eCommerce:cart')


def build_invoice(order):
    lines = [f"Invoice for order #{order.pk}",
             f"Date: {order.created_at:%Y-%m-%d %H:%M}",
             f"Customer: {order.user.username}", "", "Items:"]
    for item in order.items.all():
        lines.append(f"  {item.quantity} x {item.product_name} @ R{item.unit_price} "
                     f"= R{item.line_total}")
    lines += ["", f"TOTAL: R{order.total}", "", "Thank you for shopping with GrabSomeMore!"]
    return "\n".join(lines)


@permission_required('add_order')
@require_POST
def checkout(request):
    cart = request.session.get('cart', {})
    if not cart:
        messages.error(request, 'Your cart is empty.')
        return redirect('eCommerce:cart')

    try:
        with transaction.atomic():
            order = Order.objects.create(user=request.user)
            total = Decimal('0.00')
            for product_id, quantity in cart.items():
                product = Product.objects.select_for_update().get(pk=product_id)
                if quantity > product.stock:
                    raise ValueError(f'Not enough stock for "{product.name}" '
                                     f'(only {product.stock} left).')
                product.stock -= quantity
                product.save()
                OrderItem.objects.create(order=order, product=product,
                                         product_name=product.name,
                                         unit_price=product.price, quantity=quantity)
                total += product.price * quantity
            order.total = total
            order.save()
    except (ValueError, Product.DoesNotExist) as e:
        # Whole checkout is rolled back if anything goes wrong
        msg = str(e) if isinstance(e, ValueError) else 'A product in your cart is no longer available.'
        messages.error(request, msg + ' Please review your cart.')
        return redirect('eCommerce:cart')

    # Remove the products from the cart and email the invoice
    del request.session['cart']
    request.session.modified = True
    invoice = build_invoice(order)
    if request.user.email:
        try:
            EmailMessage(f'Your invoice - order #{order.pk}', invoice,
                         settings.DEFAULT_FROM_EMAIL, [request.user.email]).send()
            messages.success(request, f'Invoice sent to {request.user.email}.')
        except Exception:
            messages.warning(request, 'Your order was placed, but the invoice email could not be sent.')
    return redirect('eCommerce:order_detail', pk=order.pk)


@permission_required('view_order')
def order_list(request):
    return render(request, 'eCommerce/order_list.html',
                  {'orders': Order.objects.filter(user=request.user).order_by('-created_at')})


@permission_required('view_order')
def order_detail(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    return render(request, 'eCommerce/order_detail.html', {'order': order})


# ---------------------------------------------------------------------------
# Forgotten password
# ---------------------------------------------------------------------------
def hash_token(token):
    return sha256(token.encode()).hexdigest()


def generate_reset_url(request, user):
    token = secrets.token_urlsafe(16)           # sent to the user
    expiry_date = timezone.now() + timedelta(minutes=settings.RESET_TOKEN_MINUTES)
    # Only the hash is stored, so a leaked database cannot be used to reset passwords
    ResetToken.objects.create(user=user, token=hash_token(token), expiry_date=expiry_date)
    return request.build_absolute_uri(reverse('eCommerce:reset_user_password', args=[token]))


def build_email(user, reset_url):
    subject = "Password Reset"
    body = (f"Hi {user.username},\nHere is your link to reset your password: {reset_url}\n"
            f"The link expires in {settings.RESET_TOKEN_MINUTES} minutes and can only be used once.")
    return EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email])


def send_password_reset(request):
    if request.method == 'POST':
        user_email = (request.POST.get('email') or '').strip()
        for user in User.objects.filter(email__iexact=user_email):
            build_email(user, generate_reset_url(request, user)).send()
        # Same message either way, so we never reveal which emails have accounts
        messages.info(request, 'If that email belongs to an account, a reset link has been sent.')
        return redirect('eCommerce:login')
    return render(request, 'eCommerce/forgot_password.html')


def _valid_token(raw_token):
    return ResetToken.objects.filter(token=hash_token(raw_token), used=False,
                                     expiry_date__gt=timezone.now()).select_related('user').first()


def reset_user_password(request, token):
    user_token = _valid_token(token)
    if user_token is None:
        return render(request, 'eCommerce/reset_password.html', {'invalid': True})
    request.session['reset_token'] = token
    return render(request, 'eCommerce/reset_password.html')


def reset_password(request):
    token = request.session.get('reset_token')
    user_token = _valid_token(token) if token else None
    if user_token is None:
        return render(request, 'eCommerce/reset_password.html', {'invalid': True})
    if request.method != 'POST':
        return render(request, 'eCommerce/reset_password.html')

    password = request.POST.get('password')
    password_conf = request.POST.get('password_conf')
    if not password or password != password_conf:
        return render(request, 'eCommerce/reset_password.html',
                      {'errors': ['The passwords do not match.']})
    try:
        validate_password(password, user_token.user)
    except ValidationError as e:
        return render(request, 'eCommerce/reset_password.html', {'errors': e.messages})

    user_token.user.set_password(password)
    user_token.user.save()
    user_token.used = True          # a token can only be used once
    user_token.save()
    del request.session['reset_token']
    messages.success(request, 'Password changed. You can now log in.')
    return redirect('eCommerce:login')
