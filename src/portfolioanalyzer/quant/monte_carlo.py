import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
IMG_REPORT_DIR = (BASE_DIR / 'imgs' / 'reports')
if not IMG_REPORT_DIR.exists():
    IMG_REPORT_DIR.mkdir(parents=True, exist_ok=True)


class MonteCarlo:
    '''
        Initial Value of the stock/portfolio: x0
        drift: expected return
        volatility: how likely it to have extrem moves
        dt: discrete time step 
        time: over which time to simulate
    '''

    def __init__(self, x0:float, drift:float, volatility:float, dt:float=1/252, time:int=252, n_pathes:int=100):
        self.x = x0
        self.drift = drift
        self.vol = volatility
        self.dt = dt
        self.time = time
        self.n_pathes = n_pathes


    def Wt(self):
        e = np.random.normal()
        res_Wt = e * np.sqrt(self.dt)
        return res_Wt


    def GeometricBrownianMotion(self):
        '''
            dS_t+1 = µ*St*dt + vol*St*dW(t)

            Where W(t) is a Weiner process, and ε is a normal distribution 
            with a mean of zero and standard deviation of one.
        '''
        returns_path = [self.x]

        for t in range(self.time-1):
            x_prev = returns_path[-1]
            normal_value = x_prev + (x_prev * self.drift * self.dt)

            wt = self.Wt()
            value_w_shock = normal_value + (self.vol * x_prev * wt)

            returns_path.append(value_w_shock.item())

        returns_path = np.array(returns_path)

        return returns_path


    def monte_carlo_simulation(self):

        monte_matrix = np.zeros((self.time, self.n_pathes))

        for p in range(self.n_pathes):
            random_walk = self.GeometricBrownianMotion()
            monte_matrix[:, p] = random_walk

        return monte_matrix

    
    def visualize_pathes(self, sim_matrix:np.ndarray):

        # matrix shape: number of columns is the number of pathes
        m_rows, n_cols = sim_matrix.shape
        x_axis = np.arange(m_rows)

        figure = plt.figure(figsize=(14,10))

        for col in range(n_cols):
            plt.plot(x_axis, sim_matrix[:, col], alpha=0.15, lw=0.7)

        plt.title('Mone Carlo Simulated Pathes')
        plt.xlabel('Time (t)')
        plt.xlabel('Price')
        plt.tight_layout()

        figure.savefig(IMG_REPORT_DIR / 'monte_carlo.png')
        figure.clear()
        plt.close()


    def empirical_quantiles(self, sim_matrix:np.ndarray):

        m_rows, n_cols = sim_matrix.shape

        q5th = np.zeros_like(sim_matrix[:, 0])
        q25th = np.zeros_like(sim_matrix[:, 0])
        q50th = np.zeros_like(sim_matrix[:, 0])
        q75th = np.zeros_like(sim_matrix[:, 0])
        q95th = np.zeros_like(sim_matrix[:, 0])

        for t in range(n_cols):
            q5th[t] = np.quantile(sim_matrix[t], q=0.05)
            q25th[t] = np.quantile(sim_matrix[t], q=0.25)
            q50th[t] = np.quantile(sim_matrix[t], q=0.5)
            q75th[t] = np.quantile(sim_matrix[t], q=0.75)
            q95th[t] = np.quantile(sim_matrix[t], q=0.95)

