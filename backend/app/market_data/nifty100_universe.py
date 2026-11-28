"""NIFTY 100 Universe & Benchmark Registry for ECHO Intelligence.

Contains the official catalog of India's top 100 listed equities (Nifty 50 and Nifty Next 50)
along with market benchmark indices.
"""

from typing import List, Dict, Any

BENCHMARK_INDICES: List[Dict[str, Any]] = [
    {
        "symbol": "NIFTY50",
        "provider_ticker": "^NSEI",
        "name": "Nifty 50 Index",
        "exchange_code": "NSE",
        "asset_type": "index",
        "currency": "INR",
        "sector": "Broad Market",
        "industry": "Benchmark",
    },
    {
        "symbol": "NIFTYBANK",
        "provider_ticker": "^NSEBANK",
        "name": "Nifty Bank Index",
        "exchange_code": "NSE",
        "asset_type": "index",
        "currency": "INR",
        "sector": "Financial Services",
        "industry": "Banking Benchmark",
    },
    {
        "symbol": "INDIAVIX",
        "provider_ticker": "^INDIAVIX",
        "name": "India Volatility Index",
        "exchange_code": "NSE",
        "asset_type": "index",
        "currency": "INR",
        "sector": "Volatility",
        "industry": "Volatility Index",
    },
]

NIFTY_100_UNIVERSE: List[Dict[str, Any]] = [
    # --- INFORMATION TECHNOLOGY (IT) ---
    {"symbol": "TCS", "provider_ticker": "TCS.NS", "name": "Tata Consultancy Services Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Information Technology", "industry": "IT Services"},
    {"symbol": "INFY", "provider_ticker": "INFY.NS", "name": "Infosys Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Information Technology", "industry": "IT Services"},
    {"symbol": "HCLTECH", "provider_ticker": "HCLTECH.NS", "name": "HCL Technologies Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Information Technology", "industry": "IT Services"},
    {"symbol": "WIPRO", "provider_ticker": "WIPRO.NS", "name": "Wipro Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Information Technology", "industry": "IT Services"},
    {"symbol": "TECHM", "provider_ticker": "TECHM.NS", "name": "Tech Mahindra Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Information Technology", "industry": "IT Services"},
    {"symbol": "LTIM", "provider_ticker": "LTIM.NS", "name": "LTIMindtree Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Information Technology", "industry": "IT Services"},
    {"symbol": "PERSISTENT", "provider_ticker": "PERSISTENT.NS", "name": "Persistent Systems Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Information Technology", "industry": "Software"},
    {"symbol": "COFORGE", "provider_ticker": "COFORGE.NS", "name": "Coforge Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Information Technology", "industry": "IT Services"},
    {"symbol": "MPHASIS", "provider_ticker": "MPHASIS.NS", "name": "Mphasis Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Information Technology", "industry": "IT Services"},
    {"symbol": "TATAELXSI", "provider_ticker": "TATAELXSI.NS", "name": "Tata Elxsi Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Information Technology", "industry": "Design & Engineering"},

    # --- BANKING & FINANCIAL SERVICES ---
    {"symbol": "HDFCBANK", "provider_ticker": "HDFCBANK.NS", "name": "HDFC Bank Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Private Bank"},
    {"symbol": "ICICIBANK", "provider_ticker": "ICICIBANK.NS", "name": "ICICI Bank Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Private Bank"},
    {"symbol": "SBIN", "provider_ticker": "SBIN.NS", "name": "State Bank of India", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Public Bank"},
    {"symbol": "KOTAKBANK", "provider_ticker": "KOTAKBANK.NS", "name": "Kotak Mahindra Bank Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Private Bank"},
    {"symbol": "AXISBANK", "provider_ticker": "AXISBANK.NS", "name": "Axis Bank Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Private Bank"},
    {"symbol": "INDUSINDBK", "provider_ticker": "INDUSINDBK.NS", "name": "IndusInd Bank Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Private Bank"},
    {"symbol": "BANKBARODA", "provider_ticker": "BANKBARODA.NS", "name": "Bank of Baroda", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Public Bank"},
    {"symbol": "PNB", "provider_ticker": "PNB.NS", "name": "Punjab National Bank", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Public Bank"},
    {"symbol": "CANBK", "provider_ticker": "CANBK.NS", "name": "Canara Bank", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Public Bank"},
    {"symbol": "FEDERALBNK", "provider_ticker": "FEDERALBNK.NS", "name": "The Federal Bank Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Private Bank"},
    {"symbol": "IDFCFIRSTB", "provider_ticker": "IDFCFIRSTB.NS", "name": "IDFC FIRST Bank Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Private Bank"},
    {"symbol": "AUBANK", "provider_ticker": "AUBANK.NS", "name": "AU Small Finance Bank Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Small Finance Bank"},

    # --- NON-BANKING FINANCIAL COMPANIES (NBFC) & INSURANCE ---
    {"symbol": "BAJFINANCE", "provider_ticker": "BAJFINANCE.NS", "name": "Bajaj Finance Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "NBFC"},
    {"symbol": "BAJAJFINSV", "provider_ticker": "BAJAJFINSV.NS", "name": "Bajaj Finserv Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Financial Holding"},
    {"symbol": "CHOLAFIN", "provider_ticker": "CHOLAFIN.NS", "name": "Cholamandalam Investment & Finance", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "NBFC"},
    {"symbol": "SHRIRAMFIN", "provider_ticker": "SHRIRAMFIN.NS", "name": "Shriram Finance Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "NBFC"},
    {"symbol": "MUTHOOTFIN", "provider_ticker": "MUTHOOTFIN.NS", "name": "Muthoot Finance Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Gold Finance"},
    {"symbol": "HDFCLIFE", "provider_ticker": "HDFCLIFE.NS", "name": "HDFC Life Insurance Co Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Life Insurance"},
    {"symbol": "SBILIFE", "provider_ticker": "SBILIFE.NS", "name": "SBI Life Insurance Co Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Life Insurance"},
    {"symbol": "ICICIPRULI", "provider_ticker": "ICICIPRULI.NS", "name": "ICICI Prudential Life Insurance", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Life Insurance"},
    {"symbol": "ICICIGI", "provider_ticker": "ICICIGI.NS", "name": "ICICI Lombard General Insurance", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "General Insurance"},
    {"symbol": "PFC", "provider_ticker": "PFC.NS", "name": "Power Finance Corporation Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Financial Institution"},
    {"symbol": "RECLTD", "provider_ticker": "RECLTD.NS", "name": "REC Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Financial Services", "industry": "Financial Institution"},

    # --- ENERGY, OIL & GAS ---
    {"symbol": "RELIANCE", "provider_ticker": "RELIANCE.NS", "name": "Reliance Industries Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Energy", "industry": "Integrated Oil & Gas"},
    {"symbol": "ONGC", "provider_ticker": "ONGC.NS", "name": "Oil & Natural Gas Corporation Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Energy", "industry": "Oil Exploration"},
    {"symbol": "BPCL", "provider_ticker": "BPCL.NS", "name": "Bharat Petroleum Corp Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Energy", "industry": "Refining & Marketing"},
    {"symbol": "IOC", "provider_ticker": "IOC.NS", "name": "Indian Oil Corporation Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Energy", "industry": "Refining & Marketing"},
    {"symbol": "NTPC", "provider_ticker": "NTPC.NS", "name": "NTPC Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Utilities", "industry": "Thermal Power Generation"},
    {"symbol": "POWERGRID", "provider_ticker": "POWERGRID.NS", "name": "Power Grid Corporation of India", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Utilities", "industry": "Power Transmission"},
    {"symbol": "TATAPOWER", "provider_ticker": "TATAPOWER.NS", "name": "Tata Power Co Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Utilities", "industry": "Integrated Power"},
    {"symbol": "ADANIGREEN", "provider_ticker": "ADANIGREEN.NS", "name": "Adani Green Energy Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Utilities", "industry": "Renewable Power"},
    {"symbol": "ADANIPOWER", "provider_ticker": "ADANIPOWER.NS", "name": "Adani Power Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Utilities", "industry": "Power Generation"},
    {"symbol": "COALINDIA", "provider_ticker": "COALINDIA.NS", "name": "Coal India Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Energy", "industry": "Coal Mining"},
    {"symbol": "GAIL", "provider_ticker": "GAIL.NS", "name": "GAIL (India) Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Utilities", "industry": "Gas Transmission"},
    {"symbol": "PETRONET", "provider_ticker": "PETRONET.NS", "name": "Petronet LNG Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Energy", "industry": "LNG Terminal"},

    # --- AUTOMOBILE & AUTO COMPONENTS ---
    {"symbol": "ASHOKLEY", "provider_ticker": "ASHOKLEY.NS", "name": "Ashok Leyland Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Automobile", "industry": "Commercial Vehicles"},
    {"symbol": "MARUTI", "provider_ticker": "MARUTI.NS", "name": "Maruti Suzuki India Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Automobile", "industry": "Passenger Cars"},
    {"symbol": "M&M", "provider_ticker": "M&M.NS", "name": "Mahindra & Mahindra Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Automobile", "industry": "Utility Vehicles & Tractors"},
    {"symbol": "BAJAJ-AUTO", "provider_ticker": "BAJAJ-AUTO.NS", "name": "Bajaj Auto Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Automobile", "industry": "Two & Three Wheelers"},
    {"symbol": "HEROMOTOCO", "provider_ticker": "HEROMOTOCO.NS", "name": "Hero MotoCorp Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Automobile", "industry": "Two Wheelers"},
    {"symbol": "EICHERMOT", "provider_ticker": "EICHERMOT.NS", "name": "Eicher Motors Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Automobile", "industry": "Motorcycles (Royal Enfield)"},
    {"symbol": "TVSMOTOR", "provider_ticker": "TVSMOTOR.NS", "name": "TVS Motor Company Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Automobile", "industry": "Two Wheelers"},
    {"symbol": "BHARATFORG", "provider_ticker": "BHARATFORG.NS", "name": "Bharat Forge Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Automobile", "industry": "Auto Forgings"},
    {"symbol": "SAMVARDHANA", "provider_ticker": "MOTHERSON.NS", "name": "Samvardhana Motherson International", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Automobile", "industry": "Wiring & Components"},
    {"symbol": "BOSCHLTD", "provider_ticker": "BOSCHLTD.NS", "name": "Bosch Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Automobile", "industry": "Auto Technology & Components"},

    # --- FAST-MOVING CONSUMER GOODS (FMCG) ---
    {"symbol": "HINDUNILVR", "provider_ticker": "HINDUNILVR.NS", "name": "Hindustan Unilever Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Goods", "industry": "Diversified FMCG"},
    {"symbol": "ITC", "provider_ticker": "ITC.NS", "name": "ITC Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Goods", "industry": "Cigarettes & FMCG"},
    {"symbol": "NESTLEIND", "provider_ticker": "NESTLEIND.NS", "name": "Nestle India Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Goods", "industry": "Packaged Food"},
    {"symbol": "BRITANNIA", "provider_ticker": "BRITANNIA.NS", "name": "Britannia Industries Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Goods", "industry": "Bakery & Dairy"},
    {"symbol": "TATACONSUM", "provider_ticker": "TATACONSUM.NS", "name": "Tata Consumer Products Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Goods", "industry": "Beverages & Foods"},
    {"symbol": "DABUR", "provider_ticker": "DABUR.NS", "name": "Dabur India Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Goods", "industry": "Personal & Health Care"},
    {"symbol": "MARICO", "provider_ticker": "MARICO.NS", "name": "Marico Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Goods", "industry": "Hair & Edible Oils"},
    {"symbol": "GODREJCP", "provider_ticker": "GODREJCP.NS", "name": "Godrej Consumer Products Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Goods", "industry": "Household Care"},
    {"symbol": "COLPAL", "provider_ticker": "COLPAL.NS", "name": "Colgate-Palmolive (India) Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Goods", "industry": "Oral Care"},
    {"symbol": "VBL", "provider_ticker": "VBL.NS", "name": "Varun Beverages Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Goods", "industry": "Beverages & Bottling"},

    # --- METALS & MINING ---
    {"symbol": "TATASTEEL", "provider_ticker": "TATASTEEL.NS", "name": "Tata Steel Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Metals & Mining", "industry": "Steel Manufacturing"},
    {"symbol": "JSWSTEEL", "provider_ticker": "JSWSTEEL.NS", "name": "JSW Steel Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Metals & Mining", "industry": "Steel Manufacturing"},
    {"symbol": "HINDALCO", "provider_ticker": "HINDALCO.NS", "name": "Hindalco Industries Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Metals & Mining", "industry": "Aluminum & Copper"},
    {"symbol": "VEDL", "provider_ticker": "VEDL.NS", "name": "Vedanta Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Metals & Mining", "industry": "Diversified Mining"},
    {"symbol": "JINDALSTEL", "provider_ticker": "JINDALSTEL.NS", "name": "Jindal Steel & Power Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Metals & Mining", "industry": "Steel & Power"},
    {"symbol": "NMDC", "provider_ticker": "NMDC.NS", "name": "NMDC Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Metals & Mining", "industry": "Iron Ore Mining"},
    {"symbol": "SAIL", "provider_ticker": "SAIL.NS", "name": "Steel Authority of India Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Metals & Mining", "industry": "Public Sector Steel"},

    # --- PHARMACEUTICALS & HEALTHCARE ---
    {"symbol": "SUNPHARMA", "provider_ticker": "SUNPHARMA.NS", "name": "Sun Pharmaceutical Industries", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Healthcare", "industry": "Specialty Pharma"},
    {"symbol": "DRREDDY", "provider_ticker": "DRREDDY.NS", "name": "Dr. Reddy's Laboratories Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Healthcare", "industry": "Generics & APIs"},
    {"symbol": "CIPLA", "provider_ticker": "CIPLA.NS", "name": "Cipla Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Healthcare", "industry": "Respiratory & Generics"},
    {"symbol": "APOLLOHOSP", "provider_ticker": "APOLLOHOSP.NS", "name": "Apollo Hospitals Enterprise Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Healthcare", "industry": "Hospitals & Pharmacies"},
    {"symbol": "DIVISLAB", "provider_ticker": "DIVISLAB.NS", "name": "Divi's Laboratories Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Healthcare", "industry": "APIs & Custom Synthesis"},
    {"symbol": "LUPIN", "provider_ticker": "LUPIN.NS", "name": "Lupin Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Healthcare", "industry": "Pharmaceuticals"},
    {"symbol": "MANKIND", "provider_ticker": "MANKIND.NS", "name": "Mankind Pharma Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Healthcare", "industry": "Domestic Formulations"},
    {"symbol": "ZYDUSLIFE", "provider_ticker": "ZYDUSLIFE.NS", "name": "Zydus Lifesciences Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Healthcare", "industry": "Formulations & Biosimilars"},
    {"symbol": "TORNTPHARM", "provider_ticker": "TORNTPHARM.NS", "name": "Torrent Pharmaceuticals Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Healthcare", "industry": "Specialty Formulations"},
    {"symbol": "AUROPHARMA", "provider_ticker": "AUROPHARMA.NS", "name": "Aurobindo Pharma Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Healthcare", "industry": "Generics & Injectables"},

    # --- INFRASTRUCTURE, CAPITAL GOODS & DEFENCE ---
    {"symbol": "LT", "provider_ticker": "LT.NS", "name": "Larsen & Toubro Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Capital Goods", "industry": "EPC & Engineering"},
    {"symbol": "ADANIENT", "provider_ticker": "ADANIENT.NS", "name": "Adani Enterprises Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Conglomerate", "industry": "Incubation & Resources"},
    {"symbol": "ADANIPORTS", "provider_ticker": "ADANIPORTS.NS", "name": "Adani Ports & SEZ Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Infrastructure", "industry": "Ports & Logistics"},
    {"symbol": "SIEMENS", "provider_ticker": "SIEMENS.NS", "name": "Siemens Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Capital Goods", "industry": "Industrial Equipment"},
    {"symbol": "ABB", "provider_ticker": "ABB.NS", "name": "ABB India Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Capital Goods", "industry": "Electrification & Automation"},
    {"symbol": "BEL", "provider_ticker": "BEL.NS", "name": "Bharat Electronics Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Capital Goods", "industry": "Defence Electronics"},
    {"symbol": "HAL", "provider_ticker": "HAL.NS", "name": "Hindustan Aeronautics Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Capital Goods", "industry": "Aerospace & Defence"},
    {"symbol": "POLYCAB", "provider_ticker": "POLYCAB.NS", "name": "Polycab India Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Capital Goods", "industry": "Cables & Wires"},
    {"symbol": "HAVELLS", "provider_ticker": "HAVELLS.NS", "name": "Havells India Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Capital Goods", "industry": "Consumer Electricals"},
    {"symbol": "CUMMINSIND", "provider_ticker": "CUMMINSIND.NS", "name": "Cummins India Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Capital Goods", "industry": "Engines & Heavy Equipment"},

    # --- CONSUMER DISCRETIONARY, RETAIL & TELECOM ---
    {"symbol": "TITAN", "provider_ticker": "TITAN.NS", "name": "Titan Company Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Discretionary", "industry": "Jewellery & Watches"},
    {"symbol": "TRENT", "provider_ticker": "TRENT.NS", "name": "Trent Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Discretionary", "industry": "Fashion Retail (Westside/Zudio)"},
    {"symbol": "ASIANPAINT", "provider_ticker": "ASIANPAINT.NS", "name": "Asian Paints Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Discretionary", "industry": "Paints & Coatings"},
    {"symbol": "BERGEPAINT", "provider_ticker": "BERGEPAINT.NS", "name": "Berger Paints India Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Discretionary", "industry": "Paints"},
    {"symbol": "BHARTIARTL", "provider_ticker": "BHARTIARTL.NS", "name": "Bharti Airtel Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Telecommunication", "industry": "Telecom Services"},
    {"symbol": "INDIGO", "provider_ticker": "INDIGO.NS", "name": "InterGlobe Aviation Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Services", "industry": "Aviation"},
    {"symbol": "ZOMATO", "provider_ticker": "ZOMATO.NS", "name": "Zomato Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Services", "industry": "Food Delivery & Quick Commerce"},
    {"symbol": "NAUKRI", "provider_ticker": "NAUKRI.NS", "name": "Info Edge (India) Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Consumer Services", "industry": "Online Portals"},
    {"symbol": "DLF", "provider_ticker": "DLF.NS", "name": "DLF Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Real Estate", "industry": "Residential & Commercial Real Estate"},
    {"symbol": "GODREJPROP", "provider_ticker": "GODREJPROP.NS", "name": "Godrej Properties Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Real Estate", "industry": "Residential Real Estate"},
    {"symbol": "PIDILITIND", "provider_ticker": "PIDILITIND.NS", "name": "Pidilite Industries Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Chemicals", "industry": "Adhesives (Fevicol)"},
    {"symbol": "SRF", "provider_ticker": "SRF.NS", "name": "SRF Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Chemicals", "industry": "Specialty Chemicals & Packaging"},
    {"symbol": "GRASIM", "provider_ticker": "GRASIM.NS", "name": "Grasim Industries Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Conglomerate", "industry": "Viscose & Chemicals"},
    {"symbol": "ULTRACEMCO", "provider_ticker": "ULTRACEMCO.NS", "name": "UltraTech Cement Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Construction Materials", "industry": "Cement"},
    {"symbol": "AMBUJACEM", "provider_ticker": "AMBUJACEM.NS", "name": "Ambuja Cements Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Construction Materials", "industry": "Cement"},
    {"symbol": "SHREECEM", "provider_ticker": "SHREECEM.NS", "name": "Shree Cement Ltd", "exchange_code": "NSE", "asset_type": "equity", "currency": "INR", "sector": "Construction Materials", "industry": "Cement"},
]
