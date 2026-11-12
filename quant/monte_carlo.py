import pandas as pd
import numpy as np
import duckdb
import matplotlib.pyplot as plt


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

        for t in range(self.time):
            x_prev = returns_path[-1]
            normal_value = x_prev + (x_prev * self.drift * self.dt)

            wt = self.Wt()
            value_w_shock = x_prev + (self.vol * x_prev * wt)

            returns_path.append(value_w_shock.item())

        returns_path = np.array(returns_path)

        plt.plot(np.arange(0, self.time+1), returns_path)
        plt.show()


if __name__ == '__main__':

    mc = MonteCarlo(100, 0.12, 0.3)
    mc.GeometricBrownianMotion()

