import requests
import pandas as pd
import time
import matplotlib.pyplot as plt
from scipy.stats import norm
import math
import csv
import threading
from collections import defaultdict
from collections import defaultdict
import pandas as pd
from datetime import datetime

from datetime import datetime
from io import StringIO

# Function to fetch option chain data
# URL to fetch NIFTY Option Chain data from NSE India
NIFTY_OPTION_CHAIN_URL = "https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY"
BANKNIFTY_OPTION_CHAIN_URL = "https://www.nseindia.com/api/option-chain-indices?symbol=BANKNIFTY"
FINNIFTY_OPTION_CHAIN_URL = "https://www.nseindia.com/api/option-chain-indices?symbol=FINNIFTY"

# Define headers for NSE India (to mimic a browser request)
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive"
}

# Function to fetch the NIFTY option chain data
def fetch_nifty_option_chain(URL):
    try:
        session = requests.Session()
        # Get the response from NSE India for NIFTY option chain
        response = session.get(URL, headers=HEADERS)
        response.raise_for_status()  # Check if the request was successful
        option_chain_data = response.json()
        return option_chain_data
    except Exception as e:
        print(f"Error fetching data: {e}")
        return None

# Function to calculate the option Greeks using the Black-Scholes model


# Function to calculate the option Greeks using the Black-Scholes model
def calculate_greeks(option_type, S, K, T, r, sigma):
    d1 = (math.log(S / K) + (r + (sigma ** 2) / 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    
    if option_type == "call":
        delta = norm.cdf(d1)
        theta = (- (S * norm.pdf(d1) * sigma) / (2 * math.sqrt(T)) 
                 - r * K * math.exp(-r * T) * norm.cdf(d2)) / 365
        rho = K * T * math.exp(-r * T) * norm.cdf(d2)
    elif option_type == "put":
        delta = -norm.cdf(-d1)
        theta = (- (S * norm.pdf(d1) * sigma) / (2 * math.sqrt(T)) 
                 + r * K * math.exp(-r * T) * norm.cdf(-d2)) / 365
        rho = -K * T * math.exp(-r * T) * norm.cdf(-d2)
    
    gamma = norm.pdf(d1) / (S * sigma * math.sqrt(T))
    vega = S * norm.pdf(d1) * math.sqrt(T) / 100

    return delta, gamma, theta, vega, rho

# Function to calculate remaining days to expiry dynamically for weekly options
def calculate_remaining_days(expiry_date):
    current_date = datetime.now()
    remaining_days = (expiry_date - current_date).days
    return max(remaining_days, 1)  # Ensures at least 1 day

# Update the function to calculate sum of Vega & Theta
def calculate_sum_of_greeks(data, r=0.05):
    current_month = datetime.now().month
    current_year = datetime.now().year

    nifty_spot = data['records']['underlyingValue']
    #index  = data['records']['underlying']
    # Use defaultdict to accumulate Vega and Theta
    greek_sums = defaultdict(lambda: {"vega": 0, "theta": 0,"iv": 0, "oi": 0,"underlying":'X'})

    for item in data['records']['data']:
        strike_price = item['strikePrice']
        ce_data = item['CE'] if 'CE' in item else None
        pe_data = item['PE'] if 'PE' in item else None
        expiry_date_str = item['expiryDate']
        expiry_date = datetime.strptime(expiry_date_str, '%d-%b-%Y')
        
        # Only consider current month expiries
        if expiry_date.month == current_month and expiry_date.year == current_year:
            # Calculate the time to expiry in years dynamically
            T_days = calculate_remaining_days(expiry_date)
            T = T_days / 365.0
            
            if ce_data and (strike_price >= nifty_spot):  # ATM or OTM Call options
                ce_delta, ce_gamma, ce_theta, ce_vega, ce_rho = calculate_greeks(
                    "call", nifty_spot, strike_price, T, r, ce_data['impliedVolatility'])
                
                # Accumulate Vega and Theta
                key = (expiry_date_str, "CE")
                greek_sums[key]["vega"] += ce_vega
                greek_sums[key]["theta"] += ce_theta
                greek_sums[key]["iv"] += ce_data['impliedVolatility']
                greek_sums[key]["oi"] += ce_data['openInterest']
                greek_sums[key]["underlying"]=ce_data['underlying']

            if pe_data and (strike_price <= nifty_spot):  # ATM or OTM Put options
                pe_delta, pe_gamma, pe_theta, pe_vega, pe_rho = calculate_greeks(
                    "put", nifty_spot, strike_price, T, r, pe_data['impliedVolatility'])
                
                # Accumulate Vega and Theta
                key = (expiry_date_str, "PE")
                greek_sums[key]["vega"] += pe_vega
                greek_sums[key]["theta"] += pe_theta
                greek_sums[key]["iv"] += pe_data['impliedVolatility']
                greek_sums[key]["oi"] += pe_data['openInterest']
                greek_sums[key]["underlying"]=pe_data['underlying']


    # Convert the results to a DataFrame for easy visualization
    result_df = pd.DataFrame(
        [{"Expiry": key[0], "OptionType": key[1], "VegaSum": value["vega"], "ThetaSum": value["theta"], 
          "IVSum": value["iv"], "OISum": value["oi"], "Index": value["underlying"]}
         for key, value in greek_sums.items()]
    )

    return result_df

def parse_option_chain_data(data):
    records = []
    for record in data['records']['data']:
        if 'CE' in record:  # Call options data
            ce_data = record['CE']
            records.append({
                'timestamp': datetime.now(),
                'strikePrice': ce_data['strikePrice'],
                'expiryDate': ce_data['expiryDate'],
                'type': 'CALL',
                'lastPrice': ce_data['lastPrice'],
                'openInterest': ce_data['openInterest'],
                'changeInOpenInterest': ce_data['changeinOpenInterest'],
                'totalTradedVolume': ce_data['totalTradedVolume'],
                'delta': ce_data.get('delta', None),
                'gamma': ce_data.get('gamma', None),
                'theta': ce_data.get('theta', None),
                'vega': ce_data.get('vega', None),
                'iv': ce_data.get('impliedVolatility', None)
            })
        if 'PE' in record:  # Put options data
            pe_data = record['PE']
            records.append({
                'timestamp': datetime.now(),
                'strikePrice': pe_data['strikePrice'],
                'expiryDate': pe_data['expiryDate'],
                'type': 'PUT',
                'lastPrice': pe_data['lastPrice'],
                'openInterest': pe_data['openInterest'],
                'changeInOpenInterest': pe_data['changeinOpenInterest'],
                'totalTradedVolume': pe_data['totalTradedVolume'],
                'delta': pe_data.get('delta', None),
                'gamma': pe_data.get('gamma', None),
                'theta': pe_data.get('theta', None),
                'vega': pe_data.get('vega', None),
                'iv': pe_data.get('impliedVolatility', None)
            })
    return records

# Function to write data to CSV
def write_to_csv(records, filename='nifty_option_chain_with_greeks.csv'):
    # Check if the file exists
    file_exists = False
    try:
        with open(filename, 'r'):
            file_exists = True
    except FileNotFoundError:
        pass

    # Write data to the CSV file
    with open(filename, 'a', newline='') as csvfile:
        fieldnames = [
            'timestamp', 'strikePrice', 'expiryDate', 'type', 'lastPrice', 
            'openInterest', 'changeInOpenInterest', 'totalTradedVolume', 
            'delta', 'gamma', 'theta', 'vega', 'iv'
        ]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)

        # If the file doesn't exist, write the header first
        if not file_exists:
            writer.writeheader()

        # Write the records
        writer.writerows(records)


# Function to save data to CSV
def save_to_csv(data, filename):
    print(data)
    df = pd.DataFrame(data)
    df.to_csv(filename, mode='a', index=False, header=not pd.io.common.file_exists(filename))

# Function to check for duplicates
def is_duplicate_time(data_list, current_time):
    if len(data_list) == 0:
        return False
    return data_list[-1]['Time'] == current_time

def plot_line_chart(data):
    plt.figure(figsize=(10, 6))
    
    # Plot the Call and Put data
    plt.plot(data['Time'], data['Call Sum'], label='Call Options', color='blue')
    plt.plot(data['Time'], data['Put Sum'], label='Put Options', color='red')
    
    plt.xlabel('Time (minutes)')
    plt.ylabel('Sum of ATM & OTM Options')
    plt.title('Sum of ATM & OTM Options Over Time')
    plt.legend()
    plt.grid(True)
    
    # Display the plot (non-blocking)
    plt.draw()
    plt.pause(0.001)

# Function to handle plotting in a background thread
def plot_in_background(data):
    # Run the plot function in a separate thread
    plot_thread = threading.Thread(target=plot_line_chart, args=(data,))
    plot_thread.start()

# Main function to plot the data


# Driver code to fetch data, plot, and save to CSV
def main():
    
    # Get the current date and format it
    current_date = datetime.now().strftime('%Y-%m-%d')
    # Create a filename with the current date
    filename = f'/Users/parthahazarika/option_chain_data_{current_date}.csv'
    filename_iv = f'/Users/parthahazarika/option_iv_data_{current_date}.csv'

    #columns = ['Time', 'Call Sum', 'Put Sum']
    #df = pd.DataFrame(columns=columns)


    while True:
        print("Fetching data NIFTY......")
        data = fetch_nifty_option_chain(NIFTY_OPTION_CHAIN_URL)
        current_time = datetime.now().strftime('%H:%M')

        if data:
            # Parse the data
            records = parse_option_chain_data(data)
            # Write data to CSV
            #write_to_csv(records,filename)
            print(f"{len(records)} records written at {datetime.now()}")
            print("Calculating the sum of Vega and Theta for ATM and OTM options...")
            result_df = calculate_sum_of_greeks(data)
            result_df.insert(0, "CurrentTime", current_time)
            save_to_csv(result_df, filename_iv)

            #Fethc data for BankNifty
        
        print("Fetching data BANKNIFTY......")
        
        data = fetch_nifty_option_chain(BANKNIFTY_OPTION_CHAIN_URL)
        #current_time = datetime.now().strftime('%H:%M')

        if data:
            # Parse the data
            records = parse_option_chain_data(data)
            # Write data to CSV
            #write_to_csv(records,filename)
            print(f"BANKNIFTY -{len(records)} records written at {datetime.now()}")
            print("Calculating the sum of Vega and Theta for ATM and OTM options...")
            result_df = calculate_sum_of_greeks(data)
            result_df.insert(0, "CurrentTime", current_time)
            save_to_csv(result_df, filename_iv)

        print("Fetching data FINNIFTY......")
        
        data = fetch_nifty_option_chain(FINNIFTY_OPTION_CHAIN_URL)
        #current_time = datetime.now().strftime('%H:%M')

        if data:
            # Parse the data
            records = parse_option_chain_data(data)
            # Write data to CSV
            #write_to_csv(records,filename)
            print(f"FINNIFTY -{len(records)} records written at {datetime.now()}")
            print("Calculating the sum of Vega and Theta for ATM and OTM options...")
            result_df = calculate_sum_of_greeks(data)
            result_df.insert(0, "CurrentTime", current_time)
            save_to_csv(result_df, filename_iv)


        print("Sleeping for 60 seconds ....")
        # Fetch data every 1 minute
        time.sleep(60)

if __name__ == '__main__':
    plt.ion()  # Enable interactive mode for live updating charts
    main()
