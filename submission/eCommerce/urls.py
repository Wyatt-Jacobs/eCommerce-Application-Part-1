from django.urls import path
from . import views

app_name = 'eCommerce'

urlpatterns = [
    path('', views.home, name='home'),

    # accounts
    path('register/', views.register_user, name='register'),
    path('login/', views.login_user, name='login'),
    path('logout/', views.logout_user, name='logout'),

    # forgotten password
    path('forgot_password/', views.send_password_reset, name='forgot_password'),
    path('reset_password/', views.reset_password, name='reset_password'),
    path('reset_password/<str:token>/', views.reset_user_password, name='reset_user_password'),

    # stores
    path('stores/', views.store_list, name='stores'),
    path('stores/mine/', views.my_stores, name='my_stores'),
    path('stores/create/', views.create_store, name='create_store'),
    path('stores/<int:pk>/', views.store_detail, name='store_detail'),
    path('stores/<int:pk>/edit/', views.edit_store, name='edit_store'),
    path('stores/<int:pk>/delete/', views.delete_store, name='delete_store'),

    # products and reviews
    path('products/', views.product_list, name='products'),
    path('products/add/', views.add_product, name='add_product'),
    path('products/<int:pk>/', views.product_detail, name='product_detail'),
    path('products/<int:pk>/edit/', views.edit_product, name='edit_product'),
    path('products/<int:pk>/delete/', views.delete_product, name='delete_product'),
    path('products/<int:pk>/review/', views.leave_review, name='leave_review'),

    # cart, checkout, orders
    path('cart/', views.show_user_cart, name='cart'),
    path('cart/add/', views.add_item_to_cart, name='add_to_cart'),
    path('cart/remove/<int:pk>/', views.remove_from_cart, name='remove_from_cart'),
    path('cart/checkout/', views.checkout, name='checkout'),
    path('orders/', views.order_list, name='orders'),
    path('orders/<int:pk>/', views.order_detail, name='order_detail'),
]
