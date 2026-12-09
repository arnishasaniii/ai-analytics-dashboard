"""
Build the website's task pages (docs/<slug>.html): one page per problem people search for, each with
how-to steps, what they get, a short FAQ and a button into the app. Styles come from docs/guide.html,
so the pages always match the rest of the site.

    python scripts/make_pages.py        # then commit docs/
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
APP = "https://analyze-52zvneu2jgjkyefn6budkm.streamlit.app/"
BASE = "https://arnishasaniii.github.io/ai-analytics-dashboard/"

COMMON_FAQ = [
    ("Is it really free?", "Yes. There is no paid plan, no trial and no sign-up. The AI questions have a fair daily "
                           "limit per visitor; everything else is unlimited."),
    ("Is my data stored?", "No. Your file is read in memory for your visit only and is gone when you close the tab. "
                           "Only if you ask the AI a question are the question and a description of your columns "
                           "(not your rows) sent to the AI provider."),
    ("Do I need to install anything?", "No. Open it in your web browser, drop in your export, done."),
]

PAGES = [
    {
        "slug": "shopify-sales-analysis",
        "pill": "Shopify",
        "title": "Analyze your Shopify orders export, free",
        "description": "Upload your Shopify orders CSV and see revenue by product and country, customers who "
                       "stopped buying, discount impact and a forecast. Free, no sign-up, nothing stored.",
        "lead": "Drop in the orders CSV from your Shopify admin. In under a minute you see what sold, who stopped "
                "buying and whether you are on track for the month.",
        "sample": "ecommerce",
        "steps": [
            "In Shopify admin, go to <strong>Orders</strong> and click <strong>Export</strong>.",
            "Choose <strong>All orders</strong> (or a date range) and <strong>CSV for Excel, Numbers, or other "
            "spreadsheet programs</strong>. Shopify emails you the file.",
            "Open TesseraAnalysis and upload the file. The Shopify layout is recognised and the columns are filled "
            "in for you.",
        ],
        "gets": [
            "<strong>Orders, net sales and average order value</strong> counted per order, not per row, with a "
            "breakdown from gross sales to net sales that is checked against your order totals.",
            "<strong>Net sales per product</strong>: order discounts and partial refunds are shared out over each "
            "order's products; voided and fully refunded orders are left out and listed.",
            "<strong>Several currencies?</strong> They are never added together; you pick one at a time.",
            "<strong>Customers who have gone quiet</strong>: regular buyers who haven't ordered for longer than usual, "
            "as a list you can download.",
            "<strong>Discounts</strong>: discounted vs full-price orders, plus the extra sales a discount needs to break even.",
            "<strong>Products bought together</strong>, for bundles and cross-selling.",
            "A <strong>monthly goal</strong> with pace, a <strong>forecast</strong>, and a PDF report to keep or send.",
        ],
        "faq": [
            ("Does it connect to my store?", "Not directly. You upload an export, so the app never needs access to "
                                             "your Shopify account."),
        ],
    },
    {
        "slug": "stripe-payments-analysis",
        "pill": "Stripe",
        "title": "Analyze your Stripe payments export, free",
        "description": "Turn a Stripe payments CSV into a dashboard: revenue after refunds, best customers, "
                       "countries, trends and a forecast. Free, no sign-up, nothing stored.",
        "lead": "Export your payments from Stripe and see revenue after refunds, your best customers and where "
                "revenue is heading, without building a spreadsheet.",
        "sample": "saas",
        "steps": [
            "In the Stripe Dashboard, open <strong>Payments</strong> (or <strong>Transactions</strong>) and click "
            "<strong>Export</strong>.",
            "Pick the date range and the default columns, then download the CSV.",
            "Upload it to TesseraAnalysis. The Stripe layout is recognised automatically.",
        ],
        "gets": [
            "<strong>Revenue after refunds</strong>, counting only successful payments (failed ones are left out).",
            "<strong>Customers</strong>: new, active, gone quiet and lost, with the list to download.",
            "<strong>Revenue by country and product</strong>, and what changed since last week or month.",
            "A <strong>forecast</strong> with a likely range, and unusual days flagged.",
            "For subscription lists (start and cancel dates): <strong>MRR and churn</strong>.",
        ],
        "faq": [
            ("Does it need my Stripe API key?", "No, and you should never give it one. The app only reads the CSV you "
                                                "upload."),
        ],
    },
    {
        "slug": "customers-who-stopped-buying",
        "pill": "Customers",
        "title": "Find the customers who stopped buying",
        "description": "Upload your orders and see which regular customers have gone quiet, how much they were "
                       "worth, and download the list to win them back. Free, no sign-up.",
        "lead": "Your best customers rarely say goodbye; they just stop ordering. Upload your orders and see who "
                "has gone quiet, before they are lost for good.",
        "sample": "ecommerce",
        "steps": [
            "Export your orders from your shop or till (Shopify, WooCommerce, Etsy, Square, Amazon, Stripe and "
            "PayPal exports are recognised; any CSV or Excel file with a date, an amount and a customer column works).",
            "Upload the file and confirm the columns.",
            "Open the <strong>Customers</strong> tab.",
        ],
        "gets": [
            "Every customer in one group: <strong>new, active, gone quiet or lost</strong>, based on how often "
            "<em>your</em> customers usually buy (for example \"a typical customer buys every 43 days\").",
            "How much revenue the quiet customers have brought in so far, so you know what is at stake.",
            "A <strong>download of the quiet customers</strong> to send a reminder or an offer.",
            "How many customers come back for a second order, and how that changes month by month.",
        ],
        "faq": [
            ("What counts as \"gone quiet\"?", "A customer who used to buy regularly but hasn't for two to four of "
                                                "their usual gaps between orders. Longer than that counts as lost."),
        ],
    },
    {
        "slug": "do-discounts-pay-off",
        "pill": "Discounts",
        "title": "Are your discounts actually paying off?",
        "description": "Compare discounted and full-price orders, and work out how many extra sales a discount "
                       "needs to break even. Upload your orders, free, no sign-up.",
        "lead": "A discount only pays for itself if it brings enough extra sales. Upload your orders to compare "
                "discounted and full-price orders, then use the break-even calculator to see how much extra volume "
                "your discount would need.",
        "sample": "ecommerce",
        "steps": [
            "Export orders that include a discount column (Shopify, Etsy and WooCommerce exports have one; any "
            "column named like \"Discount\" or \"Promo\" works).",
            "Upload the file to TesseraAnalysis.",
            "The finding appears on the overview, with details in the breakdowns.",
        ],
        "gets": [
            "Order value and units per order, <strong>with and without a discount</strong>, counted per order "
            "so order-level discount columns don't skew the result.",
            "An honest reading: the two groups are different orders, so the comparison shows a difference, not "
            "what the discount caused.",
            "A <strong>break-even calculator</strong> (What if tab): how many extra sales a given discount needs.",
            "The share of sales made at a discount for each product or group.",
            "With a cost column: <strong>profit and margin by product</strong>, so you see the real effect.",
        ],
        "faq": [],
    },
    {
        "slug": "sales-goal-tracker",
        "pill": "Goals",
        "title": "Will you hit this month's sales target?",
        "description": "Set a monthly, quarterly or yearly sales goal and see how far you are, whether you are "
                       "on pace and how much you need per day. Free, from any sales CSV.",
        "lead": "Set a target for the month, quarter or year. The dashboard shows how far you are, whether you're on "
                "pace and what you need per day to get there.",
        "sample": "ecommerce",
        "steps": [
            "Upload any sales export with a date and an amount.",
            "In the sidebar, open <strong>Goal</strong>, pick month, quarter or year and type your target.",
            "Save the view as a link; open it next week with the new export to see the updated progress.",
        ],
        "gets": [
            "<strong>Progress</strong>: for example \"22.0K of 60.0K, 37% done with 60% of the month gone\".",
            "<strong>On pace or behind</strong>, with the expected total at the end of the period.",
            "<strong>How much is needed per day</strong> for the rest of the period.",
            "The goal also appears in the PDF report and the slides.",
        ],
        "faq": [],
    },
    {
        "slug": "csv-to-dashboard",
        "pill": "CSV and Excel",
        "title": "Turn a CSV or Excel file into a dashboard in seconds",
        "description": "Drop in a CSV, Excel file or Google Sheet and get a dashboard with key figures, written "
                       "findings, trends, a forecast and a PDF report. Free, no sign-up, nothing stored.",
        "lead": "No formulas, no pivot tables, no setup. Drop in a spreadsheet and get the dashboard an analyst "
                "would build, with the findings written out in plain words.",
        "sample": "marketing",
        "steps": [
            "Upload a CSV, TSV or Excel file (up to 25 MB and 500,000 rows) or paste a public Google Sheets link.",
            "Check the columns the app picked: the date, the main number and how to group it.",
            "Click <strong>Build dashboard</strong>.",
        ],
        "gets": [
            "<strong>Key figures</strong> with the change since the last complete week or month.",
            "<strong>Written findings</strong>: risks, opportunities and why a number changed.",
            "<strong>Trends and a forecast</strong>, comparisons between periods, and a free chart builder.",
            "<strong>Ask questions</strong> in plain English, answered from your data.",
            "Download a <strong>PDF report</strong>, <strong>slides</strong> or <strong>Excel</strong>, or share a link.",
        ],
        "faq": [],
    },
]


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def build(page: dict, head_tpl: str, script: str, others: list) -> str:
    url = f"{BASE}{page['slug']}.html"
    head = re.sub(r"<title>.*?</title>", f"<title>{esc(page['title'])} · TesseraAnalysis</title>", head_tpl)
    head = re.sub(r'<meta name="description" content="[^"]*">',
                  f'<meta name="description" content="{esc(page["description"])}">', head)
    head = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">', head)
    head = re.sub(r'<meta property="og:title" content="[^"]*">',
                  f'<meta property="og:title" content="{esc(page["title"])}">', head)
    faq = page["faq"] + COMMON_FAQ
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                         for q, a in faq]}
    extra_css = """
.cols { display:grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap:16px; margin:0 0 32px; }
.box { background:var(--surface); border:1px solid var(--line); border-radius:14px; padding:22px 24px; }
.box h2 { margin:0 0 10px; font-size:1.12rem; } .box ol, .box ul { margin:0 0 0 18px; padding:0; color:var(--ink2); }
.box li { margin:6px 0; } .shot { width:100%; border-radius:12px; border:1px solid var(--line); display:block; margin:0 0 32px; }
.faq h3 { margin:16px 0 4px; font-size:1rem; } .faq p { margin:0; color:var(--ink2); }
.more { display:flex; flex-wrap:wrap; gap:10px; margin:8px 0 32px; }
.more a { border:1px solid var(--line); background:var(--surface); border-radius:999px; padding:6px 14px;
          color:var(--ink); text-decoration:none; font-size:.92rem; } .more a:hover { border-color:var(--accent); }
"""
    steps = "".join(f"<li>{s}</li>" for s in page["steps"])
    gets = "".join(f"<li>{g}</li>" for g in page["gets"])
    faqs = "".join(f"<h3>{esc(q)}</h3><p>{esc(a)}</p>" for q, a in faq)
    more = "".join(f'<a href="{o["slug"]}.html">{esc(o["title"])}</a>' for o in others)
    body = f"""<body>
<div class="wrap">
  <header><a href="./" style="display:flex;align-items:center;gap:10px;color:inherit;text-decoration:none"><div class="mark"><i><b></b><b></b><b></b><b></b></i></div><span class="brand">TesseraAnalysis</span></a></header>
  <section class="hero" style="padding:40px 44px">
    <span class="pill">{esc(page['pill'])}</span>
    <h1>{esc(page['title'])}</h1>
    <p>{esc(page['lead'])}</p>
    <a class="cta" href="{APP}">Upload your file</a><a class="cta alt" href="{APP}?sample={page['sample']}">See an example first</a>
  </section>
  <main>
    <div class="cols">
      <section class="box"><h2>How to do it</h2><ol>{steps}</ol></section>
      <section class="box"><h2>What you get</h2><ul>{gets}</ul></section>
    </div>
    <img class="shot" src="img/overview_light.webp" width="1440" height="900" loading="lazy"
         alt="The TesseraAnalysis overview: key figures, a written summary and findings">
    <section class="box faq"><h2>Questions</h2>{faqs}</section>
    <h2 style="margin:36px 0 6px;font-size:1.1rem">More things you can check</h2>
    <nav class="more" aria-label="More guides">{more}</nav>
  </main>
  <footer>TesseraAnalysis is free and open source. · <a href="./">Home</a> · <a href="examples.html">Examples</a> · <a href="guide.html">Guide</a> · <a href="https://github.com/arnishasaniii/ai-analytics-dashboard">GitHub</a></footer>
</div>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
"""
    return head + extra_css + "</style>\n</head>\n" + body + script


def main() -> None:
    guide = (DOCS / "guide.html").read_text(encoding="utf-8")
    head_tpl = guide.split("</style>")[0]
    script = "<script>" + guide.split("<script>", 1)[1]
    for page in PAGES:
        others = [o for o in PAGES if o is not page]
        (DOCS / f"{page['slug']}.html").write_text(build(page, head_tpl, script, others), encoding="utf-8",
                                                   newline="\n")
    urls = ["", "guide.html", "examples.html"] + [f"{p['slug']}.html" for p in PAGES]
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "".join(f"  <url><loc>{BASE}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    (DOCS / "sitemap.xml").write_text(sitemap, encoding="utf-8", newline="\n")
    print(f"wrote {len(PAGES)} pages and the sitemap")


if __name__ == "__main__":
    main()
