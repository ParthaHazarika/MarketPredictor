import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime
import tkinter as tk
from tkinter import ttk
import numpy as np

# Filepath of the CSV file
current_date = datetime.now().strftime('%Y-%m-%d')
CSV_FILE = f'/Users/parthahazarika/option_iv_data_{current_date}.csv'

# Define the number of data points to display on the chart at a time
DISPLAY_POINTS = 10

# Function to read the data from the CSV file
def read_csv_data(filepath):
    try:
        df = pd.read_csv(filepath)
        df.columns = df.columns.str.strip()
        
        # Ensure 'CurrentTime' is properly formatted as a datetime object
        if 'CurrentTime' in df.columns:
            df['CurrentTime'] = pd.to_datetime(df['CurrentTime'], format='%H:%M', errors='coerce')
            df = df.dropna(subset=['CurrentTime'])
            df.sort_values(by='CurrentTime', inplace=True)
        
        return df
    except Exception as e:
        print(f"Error reading CSV file: {e}")
        return pd.DataFrame()

def main():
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
    fig, ax = plt.subplots(figsize=(10, 5))
    line_ce, = ax.plot([], [], label="Call Option (CE)", color='blue')
    line_pe, = ax.plot([], [], label="Put Option (PE)", color='red')

    # Setting up the plot with proper titles and labels
    ax.set_title("Live Options Chart")
    ax.set_xlabel("Current Time (HH:MM)")
    ax.set_ylabel("Metric Value")
    ax.legend(loc="upper left")
    plt.xticks(rotation=45)

    # Embedding Matplotlib plot in Tkinter using `FigureCanvasTkAgg`
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
    canvas = FigureCanvasTkAgg(fig, master=root)
    canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    # Initialize the starting index for display and create a scrollbar
    start_index = 0

    # Create dropdown menus
    selected_index = tk.StringVar()
    selected_expiry = tk.StringVar()
    selected_metric = tk.StringVar(value="VegaSum")  # Default metric
    selected_timeframe = tk.IntVar(value=1)  # Default to 1 minute

    index_menu = ttk.Combobox(frame, textvariable=selected_index, state="readonly")
    index_menu.grid(row=0, column=1)

    expiry_menu = ttk.Combobox(frame, textvariable=selected_expiry, state="readonly")
    expiry_menu.grid(row=0, column=3)

    metric_options = ['VegaSum', 'ThetaSum', 'IVSum', 'OISum']
    metric_menu = ttk.Combobox(frame, textvariable=selected_metric, values=metric_options, state="readonly")
    metric_menu.grid(row=0, column=5)

    timeframe_options = [1, 3, 5, 10, 15, 30, 60]
    timeframe_menu = ttk.Combobox(frame, textvariable=selected_timeframe, values=timeframe_options, state="readonly")
    timeframe_menu.grid(row=0, column=7)

    # Function to handle scrolling
    def on_scroll(*args):
        nonlocal start_index
        # Adjust the `start_index` based on the scrollbar position
        start_index = int(float(args[1]) * (len(unique_times) - DISPLAY_POINTS))
        update_chart()

    # Create a horizontal scrollbar
    scrollbar = tk.Scrollbar(root, orient=tk.HORIZONTAL, command=on_scroll)
    scrollbar.pack(side=tk.BOTTOM, fill=tk.X)

    # Function to update expiry dropdown based on index selection
    def update_expiry_dropdown(*args):
        index_filter = selected_index.get()
        if index_filter != "All indexes":
            expiry_list = df_data[df_data['Index'] == index_filter]['Expiry'].unique().tolist()
        else:
            expiry_list = df_data['Expiry'].unique().tolist()

        expiry_list.insert(0, "All expiries")
        expiry_menu['values'] = expiry_list

        if selected_expiry.get() not in expiry_list:
            selected_expiry.set(expiry_list[0])

    selected_index.trace('w', update_expiry_dropdown)

    # Function to update the chart
    def update_chart():
        nonlocal start_index
        df = read_csv_data(CSV_FILE)

        if df.empty:
            return

        # Apply the filters based on selected index and expiry
        index_filter = selected_index.get()
        expiry_filter = selected_expiry.get()
        metric = selected_metric.get()
        timeframe = selected_timeframe.get()  # Selected timeframe in minutes

        if index_filter != "All indexes":
            df = df[df['Index'] == index_filter]

        if expiry_filter != "All expiries":
            df = df[df['Expiry'] == expiry_filter]

        if df.empty:
            return

        # Resample the data based on the selected timeframe
        df.set_index('CurrentTime', inplace=True)
        resampled_df = df.groupby(['OptionType']).resample(f'{timeframe}min')[metric].sum().reset_index()

        # Extract unique CurrentTime values
        global unique_times
        unique_times = sorted(resampled_df['CurrentTime'].dt.strftime('%H:%M').unique())
        total_points = len(unique_times)
        
        # Ensure start_index is within the correct bounds
        start_index = max(0, min(start_index, total_points - DISPLAY_POINTS))
        
        # Extract the displayed range of CurrentTime values
        displayed_times = unique_times[start_index:start_index + DISPLAY_POINTS]

        # Filter data for the displayed times
        filtered_df = resampled_df[resampled_df['CurrentTime'].dt.strftime('%H:%M').isin(displayed_times)]

        if filtered_df.empty:
            return

        # Extract data for Call Options (CE) and Put Options (PE)
        df_ce = filtered_df[filtered_df['OptionType'] == 'CE']
        df_pe = filtered_df[filtered_df['OptionType'] == 'PE']

        line_ce.set_data(df_ce['CurrentTime'].dt.strftime('%H:%M'), df_ce[metric])
        line_pe.set_data(df_pe['CurrentTime'].dt.strftime('%H:%M'), df_pe[metric])

        # Set the x-axis limits
        ax.set_xlim(displayed_times[0], displayed_times[-1])

        # Adjust the y-axis limits based on the data
        min_value = min(df_ce[metric].min(), df_pe[metric].min(), 0)
        max_value = max(df_ce[metric].max(), df_pe[metric].max(), 1)
        ax.set_ylim(min_value - 10, max_value + 10)

        ax.relim()
        ax.autoscale_view()

        # Update the plot
        canvas.draw()

    # Update the scrollbar to reflect the data
    def update_scrollbar():
        if len(unique_times) > DISPLAY_POINTS:
            scrollbar.set(0, DISPLAY_POINTS / len(unique_times))
        else:
            scrollbar.set(0, 1)  # No scrolling needed

    # Periodically update data
    def refresh_data():
        update_chart()
        update_scrollbar()
        root.after(60000, refresh_data)  # Refresh every 60 seconds

    # Initial data setup
    df_data = read_csv_data(CSV_FILE)
    index_options = df_data['Index'].unique().tolist()
    index_options.insert(0, "All indexes")
    index_menu['values'] = index_options
    selected_index.set(index_options[0])

    expiry_options = df_data['Expiry'].unique().tolist()
    expiry_options.insert(0, "All expiries")
    expiry_menu['values'] = expiry_options
    selected_expiry.set(expiry_options[0])

    unique_times = sorted(df_data['CurrentTime'].dt.strftime('%H:%M').unique())
    refresh_data()

    # Start the Tkinter main loop
    root.mainloop()

if __name__ == "__main__":
    main()
