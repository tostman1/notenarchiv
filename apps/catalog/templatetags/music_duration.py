from django import template

from apps.catalog.duration import minutes_seconds

register = template.Library()
register.filter("minutes_seconds", minutes_seconds)
