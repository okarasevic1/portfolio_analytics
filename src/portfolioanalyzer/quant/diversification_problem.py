import numpy as np
import duckdb
import matplotlib.pyplot as plt
from portfolioanalyzer.database.queries import PortfolioQueries
import seaborn as sns
from datetime import datetime
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
IMG_REPORT_DIR = (BASE_DIR / 'imgs' / 'reports')

if not IMG_REPORT_DIR.exists():
    IMG_REPORT_DIR.mkdir(parents=True, exist_ok=True)



class Diversifications:

    def __init__(self, connector:duckdb.DuckDBPyConnection, roll_window=63):
        self.con = connector
        self.roll_w = roll_window
        self.queries = PortfolioQueries


    def assets_correlation(self):

        wide_df = self.con.sql(self.queries.wide_returns).to_df().set_index('Date')
        corr_matrix = wide_df.corr()

        figure = plt.figure(figsize=(14,8))
        figure.clear()

        sns.heatmap(data=corr_matrix, linewidths=1, linecolor='white', annot=False, cmap='coolwarm', label='Assets corralation')

        plt.title('Correlatione Between Assets')
        plt.tight_layout()

        plt.savefig(IMG_REPORT_DIR / 'general_corr.png')
        plt.close(figure)


    def eigenvalues(self):

        wide_df = self.con.sql(self.queries.wide_returns).to_df().set_index('Date')
        N = len(wide_df)

        assets = wide_df.columns.to_list()

        norm_eigenvalues = []
        dates_range = []

        for win in range(self.roll_w-1, N):

            current_window = wide_df[(win - self.roll_w + 1):win]

            available = [
                col for col in assets
                if not current_window[col].isnull().any()
            ]

            if len(available) < 2: 
                continue

            corr_matrix = current_window[available]
            corr_matrix = corr_matrix.corr().to_numpy()

            corr_eigenvalues = np.linalg.eigvalsh(corr_matrix)
            norm_eigenv = corr_eigenvalues.max() / len(available)
            norm_eigenvalues.append(norm_eigenv)
            dates_range.append(wide_df.index[win])

        # plot the normalized eigenvalues:
        self.plot_eigen_correlation(norm_eigenvalues, dates_range)


    def plot_eigen_correlation(self, e_values, dates):

        # dates for crisis events: 
        event_dates = [
            {'start': '2020-02-19', 'end':'2020-03-23'},
            {'start': '2020-09-02', 'end':'2020-09-23'},
            {'start': '2022-01-03', 'end':'2022-10-12'},
            {'start': '2023-07-31', 'end':'2023-10-27'},
            {'start': '2024-07-16', 'end':'2024-08-05'},
            {'start': '2025-02-19', 'end':'2025-08-08'},
        ]

        figure = plt.figure(figsize=(14,8))
        figure.clear()

        plt.plot(dates, e_values, lw=2, color='blue', label='Portfolio Rolling Correlation')

        for dt in event_dates:

            start = datetime.strptime(dt['start'], "%Y-%m-%d")
            end = datetime.strptime(dt['end'], "%Y-%m-%d")
            plt.axvspan(start, end, alpha=0.25)


        plt.title("Historical Market Stress Periods (2019-2025)")
        plt.xlabel("Date")

        plt.tight_layout()

        figure.savefig(IMG_REPORT_DIR / 'eigenvalue_corr.png')
        figure.clear()
        plt.close(figure)


