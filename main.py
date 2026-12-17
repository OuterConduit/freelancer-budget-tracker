"""Freelancer Budget Tracker. Install with py -m pip install requests."""

import re
from datetime import date
from decimal import Decimal, DecimalException, ROUND_HALF_UP

import requests

CATEGORIES = (
    "Food", "Rent", "Freelance", "Utilities", "Entertainment",
    "Salary", "Transportation", "Other",
)
TYPES = ("income", "expense")
API_URL = "https://open.er-api.com/v6/latest/USD"


def parse_amount(text):
    """Accept positive USD amounts such as .50, 25 and 1,000.00."""
    text = text.strip()
    pattern = r"(?:[0-9]{1,15}|[0-9]{1,3}(?:,[0-9]{3}){1,4})"

    if not re.fullmatch(pattern + r"(?:\.[0-9]{1,2})?|\.[0-9]{1,2}", text):
        raise ValueError("Enter an amount like 25.50 or 1,000.00.")

    amount = Decimal(text.replace(",", ""))

    if amount <= 0:
        raise ValueError("Amount must be positive.")

    return amount


def parse_date(text):
    """Use today's date if the user presses Enter."""
    text = text.strip()

    if not text:
        return date.today()

    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        raise ValueError("Use YYYY-MM-DD.")

    return date.fromisoformat(text)


def usd(amount):
    """Format dollar amounts with the correct sign placement."""
    sign = "-" if amount < 0 else ""
    return f"{sign}${abs(amount):,.2f}"


class Transaction:
    """One income or expense with a positive dollar amount."""

    def __init__(self, amount, category, kind, day):
        if category not in CATEGORIES or kind not in TYPES:
            raise ValueError("Invalid category or transaction type.")

        if not amount.is_finite() or amount <= 0:
            raise ValueError("Amount must be finite and positive.")

        self.amount = amount
        self.category = category
        self.kind = kind
        self.date = day

    def __str__(self):
        """Display expenses as negative amounts."""
        value = self.amount if self.kind == "income" else -self.amount

        return f"{self.date}  {self.kind:8}  {self.category:15}  {usd(value)}"


class BudgetManager:
    """Store transaction objects and calculate totals in USD."""

    def __init__(self):
        # Dynamic list containing individual transaction objects.
        self.transactions = []

    def add_transaction(self, record):
        """Add a new transaction to the list."""
        self.transactions.append(record)

    def filter_transactions(self, kind="All", category="All"):
        """Filter transactions by type and category."""
        return [
            t for t in self.transactions
            if (kind == "All" or t.kind == kind)
            and (category == "All" or t.category == category)
        ]

    def total(self, kind):
        """Calculate total income or total expenses."""
        amounts = (t.amount for t in self.transactions if t.kind == kind)
        return sum(amounts, Decimal("0.00"))

    def balance(self):
        """Calculate net balance by subtracting expenses from income."""
        return self.total("income") - self.total("expense")


def choose(options):
    """Keep asking until the user selects a listed number."""
    choices = {str(i): item for i, item in enumerate(options, 1)}

    for number, item in choices.items():
        print(f"{number}. {item}")

    while True:
        answer = input("Choose a number: ").strip()

        if answer in choices:
            return choices[answer]

        print("Please enter a listed number.")


def read_field(prompt, parser):
    """Retry only the field that failed validation."""
    while True:
        try:
            return parser(input(prompt))

        except ValueError as error:
            print(error)


def log_transaction(budget):
    """Collect and validate a new financial transaction."""
    print("Transaction type")
    kind = choose(TYPES)

    print("Category")
    category = choose(CATEGORIES)

    amount = read_field("Amount in USD: ", parse_amount)

    day = read_field(
        "Date (YYYY-MM-DD, Enter for today): ",
        parse_date
    )

    record = Transaction(amount, category, kind, day)
    budget.add_transaction(record)

    print("Recorded:", record)


def view_transactions(budget):
    """Display all transactions or apply selected filters."""
    if not budget.transactions:
        print("No transactions yet.")
        return

    records = budget.transactions

    if choose(("View all", "Filter")) == "Filter":
        print("Filter by type")
        kind = choose(("All",) + TYPES)

        print("Filter by category")
        category = choose(("All",) + CATEGORIES)

        records = budget.filter_transactions(kind, category)

    if not records:
        print("No matching transactions.")
        return

    print("Date        Type      Category         Amount (USD)")

    for record in records:
        print(record)


def show_summary(budget):
    """Display financial totals and unique transaction information."""

    # Sets count each category and each active day only once.
    categories = {t.category for t in budget.transactions}
    days = {t.date for t in budget.transactions}

    print("Total income:", usd(budget.total("income")))
    print("Total expenses:", usd(budget.total("expense")))
    print("Net balance:", usd(budget.balance()))
    print("Categories:", ", ".join(sorted(categories)) or "None")
    print("Active days:", len(days))
    