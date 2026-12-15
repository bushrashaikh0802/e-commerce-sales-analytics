"""
generate_dataset.py
-------------------
Generates a realistic, intentionally "dirty" e-commerce sales dataset for the
Ecommerce-Sales-Analytics project: a fictional Indian online store selling in
rupees (INR), January 2022 to December 2024.

The data is synthetic. Every person, order and number is generated here; the
patterns are modelled on how Indian e-commerce behaves, not copied from any
real company.

Why this exists
===============
A real portfolio project needs a dataset that (a) looks like it came out of a
live order-management system and (b) contains the kinds of quality problems an
analyst is actually paid to fix: duplicate rows, missing values, inconsistent
casing, wrong data types, and outliers. This script produces exactly that so the
downstream cleaning pipeline (data_cleaning.py) has meaningful work to do.

Key design choices
==================
* One market: India. States and cities are real, weighted toward the larger
  online-shopping markets (Maharashtra, Karnataka, Delhi ...). Prices are INR
  and end in 9 (Rs 1,499), payment methods follow Indian habits (UPI first,
  then Cash on Delivery; EMI only on orders of Rs 10,000+; no COD above
  Rs 50,000).
* Customers are a fixed population (5,000). Each Customer ID maps to a single,
  consistent name / gender / age / location. First names are drawn from a
  male or female list that matches the customer's gender, and surnames from
  the customer's region, so names are coherent ("Priya Kulkarni, Female, Pune").
* Products are a fixed catalogue of brands sold in India, each SKU with a
  stable category, sub-category, brand, base price and cost ratio. Cost ratios
  differ by category (electronics thin margins, fashion and beauty wide).
* Who buys what: each order's customer gender is drawn from a per-sub-category
  share (e.g. Makeup ~85% female, Men's Wear ~20% female).
* Seasonality is built from a daily demand curve:
    - ~11% more orders per year (plus ~4% price inflation), weekends busier;
    - the festive season: an October "mega sale" week and the two weeks before
      Diwali (24 Oct 2022, 12 Nov 2023, 1 Nov 2024), with a lull after it;
    - Republic Day (January) and Independence Day (August) sales;
    - the June-July end-of-season fashion sale, back-to-school books in June,
      New Year fitness in January, a wedding-season lift in Nov-Dec.
  Discounts rise during these sale periods, and deliveries slow down at peak.
* Financials are internally consistent:
      Sales  = Quantity * Unit Price * (1 - Discount)
      Profit = Sales - Cost
* Delivery time depends on the shipping mode (Same Day 0-1 days, Express 1-3,
  Standard 3-7, Economy 5-10). Same Day is only offered in metro cities.
* Dirtiness is injected LAST, on top of clean data, so we know exactly what the
  cleaning script is expected to recover.

Output
======
data/raw/ecommerce_sales_raw.csv   (~52,000 rows, dirty)

Run
===
    python python/generate_dataset.py
"""

import os
import numpy as np
import pandas as pd

# Reproducibility: fixed seed so the "raw" file is identical on every run.
RNG = np.random.default_rng(42)

N_ORDERS = 50_000          # clean orders before duplicate injection
N_CUSTOMERS = 5_000
START_DATE = pd.Timestamp("2022-01-01")
END_DATE = pd.Timestamp("2024-12-31")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW_DIR = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW_DIR, exist_ok=True)


# --------------------------------------------------------------------------- #
# 1. Reference pools (names, geography, catalogue)
# --------------------------------------------------------------------------- #
MALE_FIRST = [
    "Aarav", "Aditya", "Akash", "Amit", "Anil", "Ankit", "Arjun", "Arun",
    "Abhishek", "Ajay", "Deepak", "Dhruv", "Gaurav", "Harsh", "Ishaan",
    "Karan", "Kartik", "Kunal", "Manish", "Mohit", "Naveen", "Nikhil",
    "Pranav", "Pradeep", "Rahul", "Rajesh", "Ramesh", "Ravi", "Rohan",
    "Sachin", "Sanjay", "Shreyas", "Siddharth", "Suresh", "Tarun", "Varun",
    "Venkatesh", "Vijay", "Vikram", "Vivaan", "Yash",
]
FEMALE_FIRST = [
    "Aditi", "Aishwarya", "Ananya", "Anita", "Anjali", "Bhavna", "Deepika",
    "Divya", "Diya", "Gayatri", "Harini", "Isha", "Ishita", "Kavita", "Kavya",
    "Keerthi", "Lakshmi", "Madhuri", "Meera", "Megha", "Nandini", "Neha",
    "Nisha", "Pallavi", "Payal", "Pooja", "Priya", "Radhika", "Rekha", "Ritu",
    "Riya", "Sakshi", "Shreya", "Shweta", "Simran", "Sneha", "Sunita",
    "Sushma", "Swati", "Tanvi", "Trisha",
]
SURNAMES = {
    "North": ["Sharma", "Verma", "Gupta", "Singh", "Yadav", "Agarwal",
              "Mishra", "Chauhan", "Malhotra", "Kapoor", "Saxena", "Tiwari",
              "Gill", "Sandhu"],
    "West": ["Patil", "Deshmukh", "Joshi", "Kulkarni", "Shah", "Patel",
             "Mehta", "Desai", "Pawar", "Jadhav", "Shinde"],
    "South": ["Reddy", "Rao", "Iyer", "Nair", "Menon", "Pillai", "Krishnan",
              "Naidu", "Gowda", "Shetty", "Subramanian", "Raju"],
    "East": ["Banerjee", "Chatterjee", "Mukherjee", "Das", "Ghosh", "Bose",
             "Sen", "Dutta", "Roy", "Sinha", "Jha", "Kumar"],
}
# Smaller communities that live everywhere: their first names and surnames
# travel together so a name is always coherent.
COMMUNITIES = {
    "Muslim": (0.11,
               ["Aamir", "Adil", "Arif", "Faisal", "Imran", "Irfan", "Javed",
                "Rehan", "Salman", "Sameer", "Zaid", "Owais"],
               ["Aisha", "Alina", "Ayesha", "Farah", "Fatima", "Heena",
                "Mehreen", "Nazia", "Sana", "Shabana", "Zara"],
               ["Khan", "Ansari", "Shaikh", "Qureshi", "Siddiqui", "Syed",
                "Pathan", "Mirza"]),
    "Christian": (0.03,
                  ["Joseph", "Thomas", "George", "Anthony", "Francis",
                   "Jacob", "Sebastian"],
                  ["Mary", "Teresa", "Grace", "Rachel", "Sharon", "Angela"],
                  ["D'Souza", "Fernandes", "Pereira", "Mathew", "Varghese",
                   "Thomas", "George"]),
}

# State -> (share of customers, region, [(city, weight within state)]).
GEO = {
    "Maharashtra": (0.16, "West", [("Mumbai", .45), ("Pune", .30), ("Nagpur", .10), ("Thane", .10), ("Nashik", .05)]),
    "Karnataka": (0.12, "South", [("Bengaluru", .75), ("Mysuru", .11), ("Mangaluru", .08), ("Hubballi", .06)]),
    "Delhi": (0.11, "North", [("New Delhi", 1.0)]),
    "Uttar Pradesh": (0.09, "North", [("Noida", .30), ("Lucknow", .25), ("Ghaziabad", .20), ("Kanpur", .15), ("Varanasi", .10)]),
    "Tamil Nadu": (0.09, "South", [("Chennai", .60), ("Coimbatore", .20), ("Madurai", .12), ("Tiruchirappalli", .08)]),
    "Telangana": (0.08, "South", [("Hyderabad", .85), ("Warangal", .07), ("Karimnagar", .04), ("Nizamabad", .04)]),
    "West Bengal": (0.06, "East", [("Kolkata", .70), ("Howrah", .12), ("Siliguri", .10), ("Durgapur", .08)]),
    "Gujarat": (0.06, "West", [("Ahmedabad", .45), ("Surat", .30), ("Vadodara", .15), ("Rajkot", .10)]),
    "Haryana": (0.05, "North", [("Gurugram", .65), ("Faridabad", .20), ("Panipat", .08), ("Ambala", .07)]),
    "Rajasthan": (0.04, "North", [("Jaipur", .55), ("Jodhpur", .18), ("Udaipur", .15), ("Kota", .12)]),
    "Kerala": (0.04, "South", [("Kochi", .40), ("Thiruvananthapuram", .30), ("Kozhikode", .17), ("Thrissur", .13)]),
    "Madhya Pradesh": (0.03, "North", [("Indore", .45), ("Bhopal", .35), ("Gwalior", .10), ("Jabalpur", .10)]),
    "Punjab": (0.03, "North", [("Ludhiana", .35), ("Mohali", .25), ("Amritsar", .25), ("Jalandhar", .15)]),
    "Andhra Pradesh": (0.02, "South", [("Visakhapatnam", .45), ("Vijayawada", .30), ("Guntur", .15), ("Tirupati", .10)]),
    "Bihar": (0.02, "East", [("Patna", .65), ("Gaya", .15), ("Muzaffarpur", .12), ("Bhagalpur", .08)]),
}
STATES = list(GEO.keys())
# Cities with same-day delivery.
METROS = {"Mumbai", "Pune", "Bengaluru", "New Delhi", "Noida", "Gurugram",
          "Chennai", "Hyderabad", "Kolkata", "Ahmedabad"}

# Catalogue: Category -> (share of orders, (cost-ratio range),
#   {Sub-Category: (share of female buyers, [(brand, min price, max price)])}).
# Prices are list prices in rupees.
CATALOGUE_SPEC = {
    "Fashion": (0.33, (0.42, 0.58), {
        "Men's Wear": (0.20, [("Allen Solly", 900, 3000), ("Peter England", 800, 2800), ("Levi's", 1500, 4500), ("Roadster", 500, 1800)]),
        "Women's Wear": (0.85, [("Biba", 1200, 4500), ("W", 1000, 3500), ("FabIndia", 1200, 5000), ("Libas", 800, 3000)]),
        "Footwear": (0.35, [("Bata", 800, 3000), ("Nike", 3000, 12000), ("Puma", 2000, 8000), ("Campus", 800, 2500)]),
        "Watches": (0.30, [("Titan", 2500, 15000), ("Fastrack", 1200, 4500), ("Casio", 2000, 10000), ("Fossil", 7000, 20000)]),
    }),
    "Electronics": (0.19, (0.80, 0.90), {
        "Smartphones": (0.30, [("Samsung", 12000, 80000), ("Xiaomi", 8000, 30000), ("OnePlus", 20000, 60000), ("Apple", 60000, 140000), ("Realme", 8000, 25000)]),
        "Laptops": (0.30, [("HP", 35000, 90000), ("Dell", 38000, 110000), ("Lenovo", 32000, 95000), ("ASUS", 35000, 100000), ("Apple", 90000, 200000)]),
        "Headphones": (0.30, [("boAt", 900, 4000), ("Sony", 2500, 30000), ("JBL", 1500, 15000), ("Noise", 1000, 5000)]),
        "Smartwatches": (0.35, [("Noise", 1500, 6000), ("boAt", 1500, 5000), ("Fire-Boltt", 1200, 4000), ("Apple", 30000, 90000)]),
    }),
    "Home & Kitchen": (0.15, (0.58, 0.72), {
        "Cookware": (0.50, [("Prestige", 800, 5000), ("Hawkins", 900, 4500), ("Pigeon", 500, 3000), ("Milton", 400, 2500)]),
        "Appliances": (0.35, [("Philips", 1500, 12000), ("Bajaj", 1200, 9000), ("Havells", 1500, 10000), ("LG", 15000, 60000)]),
        "Furniture": (0.40, [("Pepperfry", 4000, 45000), ("Urban Ladder", 6000, 60000), ("Godrej Interio", 5000, 55000), ("IKEA", 1500, 30000)]),
    }),
    "Beauty": (0.15, (0.42, 0.58), {
        "Skincare": (0.65, [("Mamaearth", 300, 900), ("Himalaya", 150, 600), ("Nivea", 200, 800), ("Minimalist", 400, 900)]),
        "Makeup": (0.88, [("Lakme", 250, 1200), ("Maybelline", 300, 1100), ("Sugar", 400, 1500), ("Nykaa Cosmetics", 250, 1000)]),
    }),
    "Books": (0.10, (0.62, 0.75), {
        "Fiction": (0.45, [("Penguin", 250, 600), ("HarperCollins", 250, 650), ("Rupa", 150, 400)]),
        "Non-Fiction": (0.35, [("Penguin", 300, 900), ("Wiley", 500, 1500), ("Arihant", 250, 700)]),
    }),
    "Sports": (0.08, (0.55, 0.68), {
        "Fitness": (0.35, [("Decathlon", 500, 8000), ("Boldfit", 400, 3000), ("Cosco", 600, 4000), ("Nivia", 500, 3500)]),
        "Outdoor": (0.30, [("Decathlon", 800, 9000), ("Wildcraft", 1200, 6000), ("Nivia", 500, 2500)]),
    }),
}
CATEGORIES = list(CATALOGUE_SPEC.keys())
# Relative demand of each sub-category within its category (accessories sell
# more units than laptops or furniture).
SUB_POP = {
    "Women's Wear": 1.3, "Men's Wear": 1.1, "Footwear": 1.0, "Watches": 0.45,
    "Smartphones": 1.0, "Headphones": 1.4, "Smartwatches": 1.2, "Laptops": 0.25,
    "Cookware": 1.3, "Appliances": 1.0, "Furniture": 0.35,
    "Skincare": 1.1, "Makeup": 1.0, "Fiction": 1.0, "Non-Fiction": 1.0,
    "Fitness": 1.2, "Outdoor": 0.8,
}

# Items per order, P(1..5), by category: electronics almost always 1.
QTY_P = {
    "Fashion": [.62, .24, .09, .03, .02], "Electronics": [.93, .06, .01, 0, 0],
    "Home & Kitchen": [.78, .16, .04, .01, .01], "Beauty": [.50, .27, .13, .06, .04],
    "Books": [.60, .24, .10, .04, .02], "Sports": [.75, .17, .05, .02, .01],
}
# Everyday discount: (beta a, beta b, scale, share of orders at full price).
DISC = {
    "Fashion": (2.0, 6, 0.60, 0.20), "Electronics": (1.2, 10, 0.40, 0.40),
    "Home & Kitchen": (1.5, 8, 0.50, 0.30), "Beauty": (1.5, 8, 0.50, 0.30),
    "Books": (1.3, 8, 0.40, 0.35), "Sports": (1.5, 7, 0.50, 0.30),
}
MAX_DISC = {"Electronics": 0.30}

PAYMENT_METHODS = ["UPI", "Cash on Delivery", "Credit Card", "Debit Card",
                   "Wallet", "Net Banking", "EMI"]
PAYMENT_P = [.42, .18, .13, .11, .06, .05, .05]
SHIPPING_MODES = ["Standard", "Express", "Same Day", "Economy"]
SHIPPING_P = [.52, .30, .08, .10]

# Diwali and the big October "mega sale" week (approximate real dates).
DIWALI = {2022: "2022-10-24", 2023: "2023-11-12", 2024: "2024-11-01"}
MEGA_SALE = {2022: ("2022-09-23", "2022-09-30"), 2023: ("2023-10-08", "2023-10-15"),
             2024: ("2024-09-27", "2024-10-06")}


# --------------------------------------------------------------------------- #
# 2. Build the customer master
# --------------------------------------------------------------------------- #
def build_customers(n):
    cust_ids = [f"CUST-{i:05d}" for i in range(1, n + 1)]
    genders = RNG.choice(["Male", "Female"], n, p=[0.58, 0.42])
    # Online shoppers in India skew young: centred near 31, 18-70.
    ages = np.clip(RNG.normal(31, 9, n).round().astype(int), 18, 70)
    share = np.array([GEO[s][0] for s in STATES])
    states = RNG.choice(STATES, n, p=share / share.sum())

    comm_names = list(COMMUNITIES)
    comm_p = [COMMUNITIES[c][0] for c in comm_names]
    comm = RNG.choice(comm_names + ["General"], n, p=comm_p + [1 - sum(comm_p)])

    names, cities = [], []
    for g, s, c in zip(genders, states, comm):
        _, region, city_w = GEO[s]
        if c == "General":
            first = MALE_FIRST if g == "Male" else FEMALE_FIRST
            last = SURNAMES[region]
        else:
            _, m, f, last = COMMUNITIES[c]
            first = m if g == "Male" else f
        names.append(f"{RNG.choice(first)} {RNG.choice(last)}")
        cs, cw = zip(*city_w)
        cities.append(RNG.choice(cs, p=np.array(cw) / sum(cw)))
    return pd.DataFrame({
        "Customer ID": cust_ids,
        "Customer Name": names,
        "Gender": genders,
        "Age": ages,
        "Country": ["India"] * n,
        "State": states,
        "City": cities,
    })


# --------------------------------------------------------------------------- #
# 3. Build the product catalogue
# --------------------------------------------------------------------------- #
def build_products():
    rows = []
    pid = 1
    for category, (_, (clo, chi), subs) in CATALOGUE_SPEC.items():
        for sub, (fem, brands) in subs.items():
            mid = np.median([(lo + hi) / 2 for _, lo, hi in brands])
            for brand, lo, hi in brands:
                # Cheaper brands sell more units; a random factor makes some
                # SKUs hits and others slow movers (drives the Pareto view).
                pop = (SUB_POP[sub] * ((lo + hi) / 2 / mid) ** -0.5
                       * float(RNG.lognormal(0, 0.5)))
                rows.append({
                    "Product ID": f"PROD-{pid:04d}",
                    "Product Name": f"{brand} {sub}",
                    "Category": category,
                    "Sub-Category": sub,
                    "Brand": brand,
                    "Base Price": float(RNG.uniform(lo, hi)),
                    "Cost Ratio": round(float(RNG.uniform(clo, chi)), 3),
                    "Female Share": fem,
                    "Popularity": pop,
                })
                pid += 1
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# 4. Daily demand curve (trend x weekday x sale events), per category
# --------------------------------------------------------------------------- #
def seasonal_weight():
    """Return (days, weight[day, category], discount boost[day, category],
    peak flag[day]) for every day in the date range."""
    days = pd.date_range(START_DATE, END_DATE, freq="D")
    nd, nc = len(days), len(CATEGORIES)
    t = (days - START_DATE).days.to_numpy() / 365.25
    trend = 1.11 ** t              # ~11% more orders a year (+~4% prices)
    weekday = np.array([.94, .93, .95, .97, 1.03, 1.12, 1.15])[days.day_of_week]
    month = np.array([1.0, .90, .95, .93, .95, .97, .97, 1.0, .97, 1.05, 1.05, 1.05])[days.month - 1]
    noise = RNG.lognormal(0, 0.08, nd)
    share = np.array([CATALOGUE_SPEC[c][0] for c in CATEGORIES])
    W = (trend * weekday * month * noise)[:, None] * share[None, :]
    B = np.zeros((nd, nc))
    peak = np.zeros(nd, dtype=bool)
    col = {c: k for k, c in enumerate(CATEGORIES)}

    def event(start, end, mult, boost=0.0, cats=None, is_peak=False):
        m = (days >= pd.Timestamp(start)) & (days <= pd.Timestamp(end))
        ks = [col[c] for c in cats] if cats else range(nc)
        for k in ks:
            mk = mult[CATEGORIES[k]] if isinstance(mult, dict) else mult
            W[m, k] *= mk
            B[m, k] = np.maximum(B[m, k], boost)
        if is_peak:
            peak[m] = True

    for y in (2022, 2023, 2024):
        d = pd.Timestamp(DIWALI[y])
        s0, s1 = MEGA_SALE[y]
        event(f"{y}-01-01", f"{y}-01-31", 1.4, cats=["Sports"])              # New Year fitness
        event(f"{y}-01-18", f"{y}-01-22", 1.6, 0.10)                          # Republic Day sale
        event(f"{y}-06-01", f"{y}-07-15", 1.4, cats=["Books"])                # back to school
        event(f"{y}-06-15", f"{y}-07-15", 1.5, 0.15, cats=["Fashion"])        # end-of-season sale
        event(f"{y}-08-06", f"{y}-08-10", 1.6, 0.10)                          # Independence Day sale
        event(s0, s1, {"Electronics": 3.2, "Fashion": 2.4, "Home & Kitchen": 2.6,
                       "Beauty": 2.2, "Books": 1.6, "Sports": 1.8}, 0.12, is_peak=True)
        event(d - pd.Timedelta(days=14), d - pd.Timedelta(days=1),
              {"Electronics": 1.9, "Fashion": 2.2, "Home & Kitchen": 2.2,
               "Beauty": 1.8, "Books": 1.2, "Sports": 1.3}, 0.08, is_peak=True)  # Diwali run-up
        event(d + pd.Timedelta(days=1), d + pd.Timedelta(days=10), 0.85)       # post-Diwali lull
        event(f"{y}-11-15", f"{y}-12-15", 1.15, cats=["Fashion"])            # wedding season
        event(f"{y}-12-20", f"{y}-12-31", 1.2, 0.05)                          # year-end sale
    return days, W, B, peak


# --------------------------------------------------------------------------- #
# 5. Delivery time by shipping mode
# --------------------------------------------------------------------------- #
def ship_days(mode, metro, peak):
    n = len(mode)
    lag = np.select(
        [mode == "Same Day", mode == "Express", mode == "Standard"],
        [RNG.choice([0, 1], n, p=[.7, .3]), RNG.integers(1, 4, n), RNG.integers(3, 8, n)],
        RNG.integers(5, 11, n))                                   # Economy
    slow = (mode != "Same Day") & ~metro                          # smaller cities +0-2 days
    lag = lag + np.where(slow, RNG.integers(0, 3, n), 0)
    lag = lag + np.where(peak & (mode != "Same Day"), RNG.random(n) < 0.4, 0)
    return lag.astype(int)


# --------------------------------------------------------------------------- #
# 6. Assemble orders
# --------------------------------------------------------------------------- #
def build_orders(customers, products):
    days, W, B, peak = seasonal_weight()
    nc = len(CATEGORIES)
    flat = W.ravel()
    pick = RNG.choice(flat.size, N_ORDERS, p=flat / flat.sum())
    day_i, cat_i = pick // nc, pick % nc
    order_dates = days[day_i]
    cats = np.array(CATEGORIES)[cat_i]

    # Product within category, weighted by SKU popularity.
    prod_idx = np.empty(N_ORDERS, dtype=int)
    for c in CATEGORIES:
        m = cats == c
        pool = products.index[products["Category"] == c].to_numpy()
        w = products.loc[pool, "Popularity"].to_numpy()
        prod_idx[m] = RNG.choice(pool, m.sum(), p=w / w.sum())
    prod = products.loc[prod_idx].reset_index(drop=True)

    # Customer: gender from the sub-category's buyer mix, then a customer of
    # that gender. Skewed weights make a subset of customers loyal repeat buyers.
    cust_w = RNG.gamma(shape=1.4, scale=1.0, size=len(customers))
    female = RNG.random(N_ORDERS) < prod["Female Share"].to_numpy()
    cust_idx = np.empty(N_ORDERS, dtype=int)
    for g, m in (("Female", female), ("Male", ~female)):
        pool = customers.index[customers["Gender"] == g].to_numpy()
        w = cust_w[pool]
        cust_idx[m] = RNG.choice(pool, m.sum(), p=w / w.sum())
    cust = customers.loc[cust_idx].reset_index(drop=True)

    quantity = np.empty(N_ORDERS, dtype=int)
    discount = np.empty(N_ORDERS)
    boost = B[day_i, cat_i]
    for c in CATEGORIES:
        m = cats == c
        k = m.sum()
        quantity[m] = RNG.choice([1, 2, 3, 4, 5], k, p=QTY_P[c])
        a, b, scale, full = DISC[c]
        d = RNG.beta(a, b, k) * scale + boost[m] * RNG.uniform(0.5, 1.2, k)
        on_sale = boost[m] > 0
        d[(RNG.random(k) < np.where(on_sale, full / 4, full))] = 0.0
        discount[m] = np.clip(d, 0, MAX_DISC.get(c, 0.60))
    discount = np.round(discount, 2)

    # Prices drift up ~4% a year, wobble +/-5% between orders, and end in 9.
    t = (order_dates - START_DATE).days.to_numpy() / 365.25
    p = prod["Base Price"].to_numpy() * 1.04 ** t * RNG.uniform(0.95, 1.05, N_ORDERS)
    unit_price = np.maximum(np.round(p / 10) * 10 - 1, 49).astype(float)

    sales = np.round(quantity * unit_price * (1 - discount), 2)
    cost = np.round(quantity * unit_price * prod["Cost Ratio"].to_numpy(), 2)
    profit = np.round(sales - cost, 2)

    city = cust["City"].to_numpy()
    metro = np.isin(city, list(METROS))
    sub = prod["Sub-Category"].to_numpy()
    mode = RNG.choice(SHIPPING_MODES, N_ORDERS, p=SHIPPING_P)
    mode = np.where((mode == "Same Day") & (~metro | (sub == "Furniture")), "Express", mode)
    mode = np.where((mode == "Express") & (sub == "Furniture"), "Standard", mode)
    ship_dates = order_dates + pd.to_timedelta(ship_days(mode, metro, peak[day_i]), unit="D")

    pay = RNG.choice(PAYMENT_METHODS, N_ORDERS, p=PAYMENT_P)
    pay = np.where((pay == "EMI") & (sales < 10_000), "Credit Card", pay)
    pay = np.where((sales >= 30_000) & (RNG.random(N_ORDERS) < 0.25), "EMI", pay)
    pay = np.where((pay == "Cash on Delivery") & (sales > 50_000), "UPI", pay)

    orders = pd.DataFrame({
        "Customer ID": cust["Customer ID"].to_numpy(),
        "Customer Name": cust["Customer Name"].to_numpy(),
        "Gender": cust["Gender"].to_numpy(),
        "Age": cust["Age"].to_numpy(),
        "Country": cust["Country"].to_numpy(),
        "State": cust["State"].to_numpy(),
        "City": city,
        "Product ID": prod["Product ID"].to_numpy(),
        "Product Name": prod["Product Name"].to_numpy(),
        "Category": prod["Category"].to_numpy(),
        "Sub-Category": sub,
        "Brand": prod["Brand"].to_numpy(),
        "Quantity": quantity,
        "Unit Price": unit_price,
        "Discount": discount,
        "Sales": sales,
        "Cost": cost,
        "Profit": profit,
        "Order Date": order_dates,
        "Ship Date": ship_dates,
        "Payment Method": pay,
        "Shipping Mode": mode,
    })
    # Order IDs run in date order, as an order system would issue them.
    orders = orders.sort_values("Order Date", kind="stable").reset_index(drop=True)
    orders.insert(0, "Order ID", [f"ORD-{i:07d}" for i in range(1, N_ORDERS + 1)])
    return orders


# --------------------------------------------------------------------------- #
# 7. Inject realistic data-quality problems
# --------------------------------------------------------------------------- #
def dirty_it(df):
    df = df.copy()
    n = len(df)

    # (a) Missing values scattered across a few columns.
    for col, frac in [("Age", 0.02), ("Discount", 0.015),
                      ("Payment Method", 0.01), ("City", 0.008),
                      ("Ship Date", 0.005)]:
        idx = RNG.choice(n, int(n * frac), replace=False)
        df.loc[idx, col] = np.nan

    # (b) Inconsistent casing / whitespace in Gender and Category.
    idx = RNG.choice(n, int(n * 0.03), replace=False)
    df.loc[idx, "Gender"] = df.loc[idx, "Gender"].str.upper()
    idx = RNG.choice(n, int(n * 0.02), replace=False)
    df.loc[idx, "Gender"] = " " + df.loc[idx, "Gender"].astype(str) + " "

    # (c) A few impossible/invalid records the cleaner must drop.
    idx = RNG.choice(n, 60, replace=False)
    df.loc[idx[:20], "Quantity"] = 0                      # zero-qty orders
    df.loc[idx[20:40], "Unit Price"] = -1 * df.loc[idx[20:40], "Unit Price"]  # negative price
    df.loc[idx[40:], "Age"] = RNG.integers(150, 300, 20)  # impossible age

    # (d) Outliers: a handful of absurdly large quantities.
    idx = RNG.choice(n, 40, replace=False)
    df.loc[idx, "Quantity"] = RNG.integers(500, 2000, 40)

    # (e) Store dates as strings (as a CSV export from many systems would).
    df["Order Date"] = df["Order Date"].dt.strftime("%Y-%m-%d")
    df["Ship Date"] = pd.to_datetime(df["Ship Date"]).dt.strftime("%d/%m/%Y")

    # (f) Duplicate ~2,000 whole rows (double-submitted orders).
    dup = df.sample(2000, random_state=7)
    df = pd.concat([df, dup], ignore_index=True)

    # Shuffle so duplicates aren't all at the bottom.
    df = df.sample(frac=1, random_state=99).reset_index(drop=True)
    return df


def main():
    print("Building customer master ...")
    customers = build_customers(N_CUSTOMERS)
    print("Building product catalogue ...")
    products = build_products()
    print(f"  {len(products)} products across "
          f"{products['Category'].nunique()} categories")
    print("Assembling orders ...")
    orders = build_orders(customers, products)
    print("Injecting data-quality issues ...")
    raw = dirty_it(orders)

    out = os.path.join(RAW_DIR, "ecommerce_sales_raw.csv")
    raw.to_csv(out, index=False)
    print(f"Raw dataset written: {out}")
    print(f"  rows: {len(raw):,}  cols: {raw.shape[1]}")


if __name__ == "__main__":
    main()
