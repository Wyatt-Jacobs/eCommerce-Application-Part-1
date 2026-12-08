import re
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .models import Store, Product, Order, Review, ResetToken

PW = 'Str0ng-Passw0rd!'


def make_user(name, kind):
    c = TestCase.client_class()
    c.post(reverse('eCommerce:register'), {
        'username': name, 'email': f'{name}@example.com', 'password': PW,
        'password_conf': PW, 'account_type': kind})
    return c


class ShopTests(TestCase):
    def setUp(self):
        self.vendor = make_user('vera', 'vendor')
        self.buyer = make_user('bob', 'buyer')
        self.vendor.post(reverse('eCommerce:create_store'), {'name': 'Vera Shop', 'description': 'x'})
        self.store = Store.objects.get()
        self.vendor.post(reverse('eCommerce:add_product'), {
            'store': self.store.pk, 'name': 'Mug', 'description': 'A mug', 'price': '50.00', 'stock': 10})
        self.product = Product.objects.get()

    def test_groups_and_permissions(self):
        self.assertTrue(User.objects.get(username='vera').has_perm('eCommerce.add_store'))
        self.assertFalse(User.objects.get(username='bob').has_perm('eCommerce.add_store'))
        self.assertTrue(User.objects.get(username='bob').has_perm('eCommerce.add_order'))

    def test_weak_password_rejected(self):
        r = self.client.post(reverse('eCommerce:register'), {
            'username': 'x', 'email': 'x@x.com', 'password': '123', 'password_conf': '123',
            'account_type': 'buyer'})
        self.assertFalse(User.objects.filter(username='x').exists())

    def test_buyer_cannot_manage_stores(self):
        r = self.buyer.post(reverse('eCommerce:create_store'), {'name': 'Nope'})
        self.assertEqual(r.status_code, 403)
        r = self.buyer.post(reverse('eCommerce:delete_store', args=[self.store.pk]))
        self.assertEqual(r.status_code, 403)
        self.assertTrue(Store.objects.filter(pk=self.store.pk).exists())

    def test_vendor_cannot_edit_other_vendors_store(self):
        other = make_user('olga', 'vendor')
        r = other.post(reverse('eCommerce:edit_store', args=[self.store.pk]), {'name': 'Hacked'})
        self.assertEqual(r.status_code, 404)

    def test_anonymous_redirected_to_login(self):
        r = self.client.get(reverse('eCommerce:products'))
        self.assertEqual(r.status_code, 302)
        self.assertIn('/login/', r.url)

    def test_cart_checkout_invoice_and_verified_review(self):
        # unverified review before buying
        self.buyer.post(reverse('eCommerce:leave_review', args=[self.product.pk]),
                        {'rating': 4, 'comment': 'Looks good'})
        self.assertFalse(Review.objects.get().verified)

        self.buyer.post(reverse('eCommerce:add_to_cart'), {'item': self.product.pk, 'quantity': 3})
        self.assertEqual(self.buyer.session['cart'], {str(self.product.pk): 3})
        r = self.buyer.get(reverse('eCommerce:cart'))
        self.assertContains(r, 'Mug')

        r = self.buyer.post(reverse('eCommerce:checkout'))
        self.assertEqual(r.status_code, 302)
        self.assertNotIn('cart', self.buyer.session)          # cart emptied
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 7)               # stock reduced
        order = Order.objects.get()
        self.assertEqual(str(order.total), '150.00')
        self.assertEqual(len(mail.outbox), 1)                 # invoice emailed
        self.assertEqual(mail.outbox[0].to, ['bob@example.com'])
        self.assertIn('Mug', mail.outbox[0].body)

        # same review is now verified
        self.buyer.post(reverse('eCommerce:leave_review', args=[self.product.pk]),
                        {'rating': 5, 'comment': 'Great'})
        self.assertEqual(Review.objects.count(), 1)
        self.assertTrue(Review.objects.get().verified)

    def test_cannot_exceed_stock(self):
        self.buyer.post(reverse('eCommerce:add_to_cart'), {'item': self.product.pk, 'quantity': 99})
        self.assertNotIn('cart', self.buyer.session)


class PasswordResetTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('amy', 'amy@example.com', PW)

    def _request_link(self):
        self.client.post(reverse('eCommerce:forgot_password'), {'email': 'amy@example.com'})
        return re.search(r'http://testserver(/reset_password/[^\s]+/)', mail.outbox[-1].body).group(1)

    def test_full_reset_flow_and_single_use(self):
        link = self._request_link()
        self.assertEqual(self.client.get(link).status_code, 200)
        new = 'An0ther-Str0ng-One!'
        self.client.post(reverse('eCommerce:reset_password'), {'password': new, 'password_conf': new})
        self.assertTrue(User.objects.get(username='amy').check_password(new))
        self.assertContains(self.client.get(link), 'invalid or expired')   # used token rejected

    def test_expired_token_rejected(self):
        link = self._request_link()
        from django.utils import timezone
        from datetime import timedelta
        ResetToken.objects.update(expiry_date=timezone.now() - timedelta(minutes=1))
        self.assertContains(self.client.get(link), 'invalid or expired')

    def test_unknown_email_gives_no_email(self):
        self.client.post(reverse('eCommerce:forgot_password'), {'email': 'nobody@example.com'})
        self.assertEqual(len(mail.outbox), 0)
