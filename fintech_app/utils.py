import datetime

def add_one_month(orig_date):
    """
    Safely adds exactly 1 month to a given date, adjusting for month-end limits.
    e.g. Jan 31 -> Feb 28 (or Feb 29 in leap years).
    """
    year = orig_date.year + (orig_date.month // 12)
    month = (orig_date.month % 12) + 1
    day = orig_date.day
    while True:
        try:
            return datetime.date(year, month, day)
        except ValueError:
            day -= 1
