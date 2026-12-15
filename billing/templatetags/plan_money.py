from django import template

register = template.Library()


@register.simple_tag
def plan_money(amount, currency, lang):
    if amount is None:
        return "—"
    if currency == "USD":
        return f"${amount:,.2f}"
    price = f"৳{amount:,.2f}".removesuffix(".00")
    return price.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if lang == "bn" else price
