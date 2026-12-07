import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

os.makedirs("charts", exist_ok=True)
sns.set_theme(style="whitegrid")


#ISM2411 Capstone — [Accounting - Accounts Payable Ledger] Analysis
#Author: On Luu
#Date:   [12-06-26]

#Business Questions:
#  1. Which expense category was the direct cause for the most spend and is that the case for every departments?
#  2. Do a select few vendors make up most of the spend?
#  3. Are invoices being paid on time for each payment?
#  4. Which months are above the monthly average/outperform the others?

# AI Disclosure: helped me figure out how to color my charts, helped me figure out how to use chart axis ticks and rotations.

# ── 1. LOAD ───────────────────────────────────────────────────
DATA_FILE = "data/capstone_accounting.csv"
df = pd.read_csv(DATA_FILE)
print("Raw shape:", df.shape)
print(df.head())
df.info()
print(df.isnull().sum())
print(df.describe())


# ── 2. CLEAN ──────────────────────────────────────────────────
# Document every decision with a comment explaining WHY.

# Standardize column names
# reason: to get rid of spaces and capitals to make things easier to type moving forward
df.columns = df.columns.str.lower().str.replace(" ", "_")

# Remove exact duplicate rows
# reason: because having the same invoice twice would double the spending amount
df = df.drop_duplicates()
print("After removing duplicates:", df.shape)

# Parse invoice_date: the column has mixed formates (like 2025-01-05, 01/30/2025, January 30 2025)
# Reason: converting all dates to one standard format instead of deleting them
def parse_date(value): 
    if pd.isna(value): 
        return pd.NaT
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%B %d %Y"):
        try:
            return pd.to_datetime(value, format=fmt)
        except ValueError:
            continue
    return pd.NaT #for this, dates like "2025-13-01" cant be parsed, so bye

df["invoice_date"] = df["invoice_date"].apply(parse_date)

# Drop rows with no usable invoice date
# Reason: cant put an invoic in a month or quarter without a valid date
df = df.dropna(subset=["invoice_date"])
print("after fixing dates:", df. shape)

# Fix amount: strip "$" and "," and convert to a number
# reason: money stored as a text cannot be added or averaged
df["amount"] = df["amount"].str.replace("$", "", regex=False).str.replace(",", "", regex=False).astype(float)

# Exclude credit memos (negative amounts)
# Reason: The negative amount means the vendor owes me money which is a credit memo
# the questions i chose regard spending so the credits are seperate and not mixed in with the others
credits = df[df["amount"] < 0]
df = df[df["amount"] > 0]
print(f"Credit memos set aside: {len(credits)} rows totaling ${credits['amount'].sum():,.2f}")

# Remove impossible values that describe() reveals
# Reason: days_to_pay of 9999 is a sort of a placeholder 
# I am making it blank so its treated like the other missing values
df["days_to_pay"] = df["days_to_pay"].replace(9999, float("nan"))

# Fill missing days_to_pay with the median for that payment term
# reason: its only about 2% of rows, and so the median isnt confused by the outliers
df["days_filled"] = df["days_to_pay"].isna()
df["days_to_pay"] = df["days_to_pay"].fillna(df.groupby("payment_terms")["days_to_pay"].transform("median"))

# Fill missing department with "Unknown"
# reason: this is a text column so i wanted to keep the row preserve the spending amount
df["department"] = df["department"].fillna("Unknown")

# Fix category typos: case and spaces first, then the misspellings
# Reason: fixing the spelling with "MARKETING" and "marketing" because they wouldve been seen as different categories
df["expense_category"] = df["expense_category"].str.strip().str.title()
df["expense_category"] = df["expense_category"].replace(
    {"Office Suplies": "Office Supplies", "Sofware": "Software"}
)

# Remove duplicates
# Reason: spending would be couble counted if the invoice is entered twice
df = df.drop_duplicates()
print("Clean shape:", df.shape)


# ── 3. DERIVED COLUMNS ────────────────────────────────────────
# month and quarter

# Question 4 compares spend month by month, so i need a column for it
df["month"] = df["invoice_date"].dt.month
df["quarter"] = df["invoice_date"].dt.quarter

# terms_days
# to decide if an invoice is late, I need the allowed days as a number
df["terms_days"] = df["payment_terms"].str.extract(r"(\d+)").astype(int)

# paid_late
# True when days_to_pay is more than the days that the term allows
df["paid_late"] = df["days_to_pay"] > df["terms_days"]

# total_spend
# adds up the amounts in the cleaned data and saves it 
total_spend = df["amount"].sum()


# ── 4. DESCRIPTIVE SUMMARY ──────────────────────────────────────────────
print("\nDescriptive stats (clean):")
print(df.describe())
print("\nSpend by department:")
print(df.groupby("department")["amount"].sum().sort_values(ascending=False))



# ── 5. BUSINESS QUESTION 1 ──────────────────────────────────────────────
# Which expense category was the direct cause for the most spend and is that the case for every departments?

# this is total spend and shar of total for all of the categories
cat_spend = df.groupby("expense_category")["amount"].sum().sort_values(ascending=False)
cat_share = cat_spend / total_spend * 100
print("\nQ1 - Share of spend by category (%):")
print(cat_share.round(1))

# top category in every department
top_by_dept = df.groupby(["department", "expense_category"])["amount"].sum().reset_index()
top_by_dept = top_by_dept.loc[top_by_dept.groupby("department")["amount"].idxmax()]
print("\nTop category in each department:")
print(top_by_dept[["department", "expense_category"]])

# this is a horizontal bar chart depicting total spend
plt.figure(figsize=(9, 5))
sns.barplot(x=cat_spend.values / 1e6, y=cat_spend.index, color="#2f6fa3")
plt.title("Total Spend by Expense Category (2025)")
plt.xlabel("Total spend (millions of $)")
plt.ylabel("Expense category")
plt.tight_layout()
plt.savefig("charts/q1_spend_by_category.png", dpi=150, bbox_inches="tight")  # saved BEFORE show
plt.close()

# finding: software drove 6.03 million dollars which is 30.1% of the total spend but it isnt the top category everywhere.



# ── 6. BUSINESS QUESTION 2 ──────────────────────────────────────────────
# Do a a select few vendors make up most of the spend?

# this is to show total spend, running total for every vendor, and share of total
vendor_spend = df.groupby("vendor")["amount"].sum().sort_values(ascending=False)
vendor_share = vendor_spend / total_spend * 100
cum_share = vendor_share.cumsum()
print("\nQ2 - Vendor share of spend (%):")
print(vendor_share.round(1))
print("Top 3 vendors share:", round(vendor_share.head(3).sum(), 1), "%")
print("Top 5 vendors share:", round(vendor_share.head(5).sum(), 1), "%")

# chart
plt.figure(figsize=(10, 6))
plt.bar(vendor_spend.index, vendor_spend.values / 1e6, color="gray")
plt.title("Total Spend by Vendor (2025)")
plt.xlabel("Vendor")
plt.ylabel("Total spend (millions of $)")
plt.xticks(rotation=60, ha="right")
plt.tight_layout()
plt.savefig("charts/q2_vendor_concentration.png", dpi=150, bbox_inches="tight")  
plt.close()

#finding: the 3 vendors at the top made up 44.6% of spend and the top 5 made up 65.4%



# ── 7. BUSINESS QUESTION 3 ──────────────────────────────────────────────
# Are invoices being paid on time for each payment (15 / 30 / 60)?

# Keeps only rows where payment was recorded
real = df[~df["days_filled"]]

# this is the percent of invoices paid late
late_pct = real.groupby("payment_terms")["paid_late"].mean() * 100
print("\nQ3 - % paid late by payment terms:")
print(late_pct.round(1))
print("Overall % paid late:", round(real["paid_late"].mean() * 100, 1))

# Chart 
plt.figure(figsize=(7, 5))
plt.bar(late_pct.index, late_pct.values, color="gray")
plt.title("Share of Invoices Paid After the Due Date, by Payment Terms")
plt.xlabel("Payment terms")
plt.ylabel("Invoices paid late (%)")
plt.ylim(0, 100)
plt.tight_layout()
plt.savefig("charts/q3_late_payment_by_terms.png", dpi=150, bbox_inches="tight") 
plt.close()

# Finding: 50.9% of net 15 invoices got paid late, 28.1% of net 30 and 25.8% of net 60. 34.8% of invoices are paid late



# ── 8. BUSINESS QUESTION 4 ──────────────────────────────────────────────
# Which months are above the monthly average/outperform the others?

# This is the total spend for each month and the average for each month
monthly = df.groupby("month")["amount"].sum()
monthly_avg = monthly.mean()
print("\nQ4 - Monthly spend ($):")
print(monthly.round(0))
print("Monthly average:", round(monthly_avg, 0))

# How far the months are from the average whether thats above or below, in percent form
print("% vs average:")
print(((monthly / monthly_avg - 1) * 100).round(1))

# Chart
plt.figure(figsize=(9, 5))
plt.plot(monthly.index, monthly.values / 1e6, marker="o", color="black", label="Monthly spend")
plt.axhline(monthly_avg / 1e6, color="gray", linestyle="--", label="Monthly average")
plt.xticks(range(1, 13), ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
plt.title("Monthly Spend vs. Monthly Average (2025)")
plt.xlabel("Month of invoice date")
plt.ylabel("Total spend (millions of $)")
plt.legend()
plt.tight_layout()
plt.savefig("charts/q4_monthly_spend.png", dpi=150, bbox_inches="tight") 
plt.close()

# Finding: January and December are the outperformers they make up 26.4% of the annual spend


# ── 9. SAVE CLEAN DATA ──────────────────────────────────────────────────
# this code keeps a copy of the data and the original file stays the same. to_csv assigns the table to a new file
df.to_csv("data/clean_data.csv", index=False)
print("\nCapstone complete. Clean data saved to data/clean_data.csv")