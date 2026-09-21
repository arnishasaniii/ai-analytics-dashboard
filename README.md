 AI Analytics Dashboard

A data analytics web app built with Python and Streamlit.
Upload any CSV or Excel file and the app builds a full dashboard automatically.

Live demo: https://analyze-52zvneu2jgjkyefn6budkm.streamlit.app/
Password: Prishtina01./

 What it does

Upload any CSV or Excel file and the app will:
- Clean the data automatically — handles nulls, wrong data types, duplicates
- Detect your columns and build charts without any setup
- Generate written analyst findings from the data
- Forecast future trends using linear regression
- Let you ask questions about your data in plain English using AI (Groq API)
- Export an executive summary as PDF
- Let you download the cleaned dataset as CSV

 How to use it

1. Open the live link above and enter the password
2. Upload any CSV or Excel file
3. Confirm which columns are your date, metric and category
4. The dashboard builds automatically
5. Optional: add a free Groq API key in the sidebar to enable the AI chat feature



I came up with the idea after my internship at Coca-Cola HBC Kosovo where I spent
time building manual reports and dashboards. I wanted a tool where you just drop
any file and get a full analysis instantly — no setup, no code needed from the user.

The app works on any dataset — sales data, HR data, financial data, anything.
I built it to work the way a senior analyst thinks:
clean first, summarize KPIs, find the trend, flag the outliers, recommend action.


Technical features

- Auto column detection for date, metric and category columns
- Data cleaning pipeline — nulls, type conversion, duplicates, empty strings
- KPI cards, bar charts, pie charts, trend lines, heatmaps
- Period over period growth calculation
- Linear trend forecast for next 4 periods
- Natural language Q&A powered by Groq API — asks questions, runs pandas code, explains results
- PDF executive summary export
- Password protection for private deployments
- Works on any CSV or Excel file


Stack
Python, Streamlit, pandas, numpy, plotly, Groq API, fpdf


Deployment
Deployed on Streamlit Community Cloud — free tier, always on.
