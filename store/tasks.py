from celery import shared_task
from templated_mail.mail import BaseEmailMessage

from store.models import Order


@shared_task
def send_order_confirmation(order_id):
    order = Order.objects \
        .select_related('customer__user') \
        .prefetch_related('items__product') \
        .get(pk=order_id)
    user = order.customer.user

    message = BaseEmailMessage(
        template_name='emails/order_confirmation.html',
        context={'order': order, 'user': user},
    )
    message.send([user.email])
