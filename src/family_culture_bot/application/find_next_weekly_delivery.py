from datetime import date

from family_culture_bot.domain.weekly_delivery import find_next_delivery_date


def find_next_weekly_delivery(day: date) -> date:
    """Indica la fecha del próximo envío semanal a partir de `day`."""
    return find_next_delivery_date(day)
