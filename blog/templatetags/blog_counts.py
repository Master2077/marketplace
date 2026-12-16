from django import template
from blog.counts import compact_count

register = template.Library()
register.filter("compact_count", compact_count)
