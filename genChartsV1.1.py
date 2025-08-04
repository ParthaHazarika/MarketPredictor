import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime
import tkinter as tk
from tkinter import ttk
import numpy as np

# Filepath of the CSV file
current_date = datetime.now().strftime('%Y-%m-%d')
CSV_FILE = f'/Users/parthahazarika/option_iv_data_{current_date}.csv'

# Function to read the data from the CSV file
def read_csv_data(filepath):
    try:
        df = pd.read_csv(filepath)
        
        # Remove leading/trailing whitespaces from column names
        df.columns = df.columns.str.strip()
        
        # Check if 'CurrentTime' exists after loading
        if 'CurrentTime' not in df.columns:
            print("Error: 'CurrentTime' column not found in the dataset.")
            print("Columns available in the dataset:", df.columns.tolist())
            return pd.DataFrame()  # Return empty DataFrame if not found
        
        return df
    except Exception as e:
        print(f"Error reading CSV file: {e}")
        return pd.DataFrame()

# Initialize the root window
root = tk.Tk()
root.title("Options Live Chart")
root.geometry("1200x700")

# Create a frame for the dropdown menus
frame = tk.Frame(root)
frame.pack(side=tk.TOP, pady=10)

# Create labels for the dropdowns
tk.Label(frame, text="Select Index:").grid(row=0, column=0, padx=10)
tk.Label(frame, text="Select Expiry Date:").grid(row=0, column=2, padx=10)
tk.Label(frame, text="Select Metric:").grid(row=0, column=4, padx=10)
tk.Label(frame, text="Select Timeframe (mins):").grid(row=0, column=6, padx=10)

# Create the Matplotlib figure and axes
fig, ax = plt.subplots()
line_ce, = ax.plot([], [], label="Call Option (CE)", color='blue')
line_pe, = ax.plot([], [], label="Put Option (PE)", color='red')

# Setting up the plot with proper titles and labels
ax.set_title("Live Options Chart")
ax.set_xlabel("Current Time (HH:MM)")
ax.set_ylabel("Metric Value")
ax.legend(loc="upper left")
plt.xticks(rotation=45)

# Enable zooming and scrolling using Matplotlib's pan and zoom functionality
ax.set_xlim(auto=True)  # Enable auto-scaling for the x-axis
ax.set_ylim(auto=True)  # Enable auto-scaling for the y-axis

# Embedding Matplotlib plot in Tkinter using `FigureCanvasTkAgg`
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
canvas = FigureCanvasTkAgg(fig, master=root)
canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

# Fetch data and update the dropdown options
df_data = read_csv_data(CSV_FILE)
index_options = df_data['Index'].unique().tolist()
index_options.insert(0, "All indexes")  # Add "All indexes" as the first option

# Create the dropdown menus
selected_index = tk.StringVar()
selected_index.set(index_options[0])  # Default to "All indexes"
index_menu = ttk.Combobox(frame, textvariable=selected_index, values=index_options, state="readonly")
index_menu.grid(row=0, column=1)

selected_expiry = tk.StringVar()
expiry_menu = ttk.Combobox(frame, textvariable=selected_expiry, state="readonly")
expiry_menu.grid(row=0, column=3)

# Add a new dropdown for metric selection
metrics_options = ['VegaSum', 'ThetaSum', 'Index', 'IVSum', 'OISum']
selected_metric = tk.StringVar(value='VegaSum')  # Default to VegaSum
metric_menu = ttk.Combobox(frame, textvariable=selected_metric, values=metrics_options, state="readonly")
metric_menu.grid(row=0, column=5)

# Add a new dropdown for timeframe selection
timeframe_options = [1, 3, 5, 10, 15, 30, 60]
selected_timeframe = tk.IntVar(value=1)  # Default to 1 minute
timeframe_menu = ttk.Combobox(frame, textvariable=selected_timeframe, values=timeframe_options, state="readonly")
timeframe_menu.grid(row=0, column=7)

# Function to update expiry dropdown based on index selection
def update_expiry_dropdown(*args):
    index_filter = selected_index.get()
    
    if index_filter != "All indexes":
        expiry_list = df_data[df_data['Index'] == index_filter]['Expiry'].unique().tolist()
    else:
        expiry_list = df_data['Expiry'].unique().tolist()
    
    expiry_list.insert(0, "All expiries")  # Add "All expiries" as the first option
    expiry_menu['values'] = expiry_list
    
    if selected_expiry.get() not in expiry_list:
        selected_expiry.set(expiry_list[0])

selected_index.trace('w', update_expiry_dropdown)
update_expiry_dropdown()  # Initial call to populate expiry dropdown

# Refresh function to update the dropdown menu based on CSV updates
def refresh_data():
    global df_data, index_options
    df_data = read_csv_data(CSV_FILE)
    
    # Update the index dropdown
    new_index_options = df_data['Index'].unique().tolist()
    new_index_options.insert(0, "All indexes")
    
    if sorted(new_index_options) != sorted(index_options):
        index_options = new_index_options
        index_menu['values'] = index_options
        if selected_index.get() not in index_options:
            selected_index.set(index_options[0])

    update_expiry_dropdown()  # Update expiry dropdown based on the selected index
    root.after(60000, refresh_data)  # Check every 60 seconds

# Function to update the plot
def update_chart():
    # Read the current CSV data
    df = read_csv_data(CSV_FILE)
    
    # Filter data based on selected index and expiry
    index_filter = selected_index.get()
    expiry_filter = selected_expiry.get()
    metric = selected_metric.get()
    timeframe = selected_timeframe.get()  # Selected timeframe in minutes

    if index_filter != "All indexes":
        df = df[df['Index'] == index_filter]

    if expiry_filter != "All expiries":
        df = df[df['Expiry'] == expiry_filter]
    else:
        df = df.groupby(['CurrentTime', 'OptionType'], as_index=False)[metric].sum()

    if not df.empty:
        # Ensure 'CurrentTime' column is present and properly formatted
        if 'CurrentTime' not in df.columns:
            print("Error: 'CurrentTime' column not found in the dataset.")
            return
        
        # Convert 'CurrentTime' to datetime if not already
        df['CurrentTime'] = pd.to_datetime(df['CurrentTime'], format='%H:%M', errors='coerce')
        df = df.dropna(subset=['CurrentTime'])  # Drop rows where 'CurrentTime' couldn't be converted
        
        df.sort_values(by="CurrentTime", inplace=True)

        # Resample data based on selected timeframe
        df.set_index('CurrentTime', inplace=True)
        
        # Use the 'min' instead of 'T' for resampling
        resampled_df = df.groupby('OptionType').resample(f'{timeframe}min')[metric].sum().reset_index()

        # Handle if selected timeframe is larger than available data
        if len(resampled_df['CurrentTime'].unique()) <= 1:
            # Not enough data points for the selected timeframe
            resampled_df = df.reset_index()  # Use the actual data

        # Handle NaN or infinite values
        resampled_df.replace([np.inf, -np.inf], np.nan, inplace=True)
        resampled_df.dropna(subset=[metric], inplace=True)

        # Extract data for Call Options (CE) and Put Options (PE)
        df_ce = resampled_df[resampled_df['OptionType'] == 'CE']
        df_pe = resampled_df[resampled_df['OptionType'] == 'PE']
        
        # Set data for lines
        line_ce.set_data(df_ce["CurrentTime"].dt.strftime('%H:%M'), df_ce[metric])
        line_pe.set_data(df_pe["CurrentTime"].dt.strftime('%H:%M'), df_pe[metric])

        # Adjust the x and y axis limits based on data
        if not df_ce.empty and not df_pe.empty:
            min_metric_value = min(df_ce[metric].min(), df_pe[metric].min(), 0) - 10
            max_metric_value = max(df_ce[metric].max(), df_pe[metric].max(), 0) + 10
            
            ax.set_xlim(df_ce["CurrentTime"].min().strftime('%H:%M'), df_ce["CurrentTime"].max().strftime('%H:%M'))
            ax.set_ylim(min_metric_value, max_metric_value)
    
    ax.relim()
    ax.autoscale_view()
    ax.set_title(f"Live {metric} Chart")  # Update the title based on the selected metric
    ax.set_ylabel(f"{metric} Value")
    canvas.draw()
    
    # Schedule the update_chart function to be called again after 1000 milliseconds (1 second)
    root.after(1000, update_chart)

# Initial call to refresh data and start the update loop
refresh_data()  # Initial call to refresh data
update_chart()  # Initial call to start updating the chart

# Start the Tkinter loop
root.mainloop()
