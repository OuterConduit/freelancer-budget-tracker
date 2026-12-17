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

def convert_balance(balance):
    """Fetch USD rates and convert the balance locally."""
    code = input("Currency code (EUR, ILS, GBP, etc.): ").strip().upper()

    # Validate the currency code before requesting exchange rates.
    if not re.fullmatch("[A-Z]{3}", code):
        print("Enter a three-letter currency code.")
        return

    try:
        # Request live exchange rates from the public API.
        response = requests.get(API_URL, timeout=10)
        response.raise_for_status()

        # Parse JSON into a dictionary using Decimal for rates.
        data = response.json(parse_float=Decimal)

        if data["result"] != "success" or data["base_code"] != "USD":
            raise ValueError

        rates = data["rates"]

        if not isinstance(rates, dict) or not rates:
            raise ValueError

        if code not in rates:
            print("Unsupported currency code.")
            return

        # Extract and validate the selected exchange rate.
        rate = Decimal(str(rates[code]))

        if not rate.is_finite() or rate <= 0:
            raise ValueError

        # Round the converted balance to two decimal places.
        converted = (balance * rate).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    except requests.Timeout:
        print("Request timed out. Try again later.")

    except (ValueError, KeyError, TypeError, DecimalException):
        print("Invalid exchange data. Try again later.")

    except requests.RequestException:
        print("Could not fetch rates. Check your connection and retry.")

    else:
        print(f"1 USD = {rate} {code}")
        print(f"{usd(balance)} USD = {converted:,.2f} {code}")
        print("Rates updated:", data.get("time_last_update_utc", "Unknown"))
        print("Rates by ExchangeRate-API (https://www.exchangerate-api.com)")


def main():
    """Run the interactive financial tracking application."""
    budget = BudgetManager()

    print("Freelancer Budget Tracker | Records clear on exit.")

    # Continue displaying the menu until the user chooses to exit.
    while True:
        print("\n1. Log a transaction")
        print("2. View or filter transactions")
        print("3. Show net balance")
        print("4. Convert balance")
        print("5. Exit")

        choice = input("Choose 1-5: ").strip()

        if choice == "1":
            log_transaction(budget)

        elif choice == "2":
            view_transactions(budget)

        elif choice == "3":
            show_summary(budget)

        elif choice == "4":
            convert_balance(budget.balance())

        elif choice == "5":
            print("Goodbye!")
            break

        else:
            print("Enter a number from 1 to 5.")


# Start the application and handle unexpected interruptions safely.
if __name__ == "__main__":
    try:
        main()

    except (KeyboardInterrupt, EOFError):
        print("\nGoodbye!")
        