import pandas as pd
from chronos.chronos2 import preprocess, Chronos2Pipeline
from chronos.chronos2.trainer import EvaluateAndSaveFinalStepCallback
import torch
import os
from pathlib import Path
import matplotlib.pyplot as plt


BASE_DIR = Path(__file__).resolve().parents[2]

DEFAULT_MODEL = (
    Path(__file__).resolve().parent / 'models' / 'chronos-2-finetuned' / 'finetuned-ckpt'
)

IMG_REPORT_DIR = (BASE_DIR / 'imgs' / 'reports')
if not IMG_REPORT_DIR.exists():
    IMG_REPORT_DIR.mkdir(parents=True, exist_ok=True)


class TimeGan:

    def __init__(self, context_length:int, prediction_length:int, data_frame:pd.DataFrame):
        self.context_length = context_length
        self.prediction_length = prediction_length
        self.prices_df = self.load_data(data_frame)
        self.device = self.device_checker()


    def device_checker(self):

        if torch.cuda.is_available():
            return 'cuda'

        elif torch.mps.is_available():
            return 'mps'

        return 'cpu'


    def load_data(self, prices_df:pd.DataFrame) -> pd.DataFrame:

        prices_df['Date'] = pd.to_datetime(prices_df['Date'])
        prices_df = prices_df.sort_values(by='Date')
        prices_df['id'] = 0

        prices_df['TARGET'] = prices_df['Close'].shift(-1)
        prices_df = prices_df.dropna()

        return prices_df


    def split_data(self, prices_df:pd.DataFrame, val_pct=0.1, test_pct=0.15) -> pd.DataFrame:

        test_size = int(test_pct * prices_df.shape[0])
        test_df = prices_df[-test_size:]
        sub_prices_df = prices_df[:-test_size]

        val_size = int(val_pct * sub_prices_df.shape[0])
        val_df = prices_df[-val_size:]
        train_df = sub_prices_df[:-val_size]

        return train_df, val_df, test_df


    def _model_initialization(self):

        if DEFAULT_MODEL.exists():
            # Load fine-tuned models 
            finetuned_mdl = Chronos2Pipeline.from_pretrained(DEFAULT_MODEL, device_map=self.device)
            return finetuned_mdl
        
        else:

            print('Finetuning of the model. It may take a little bit time to complete')
            train_df, val_df, test_data = self.split_data(self.prices_df)

            train_inputs = preprocess.from_data_frame(
                train_df, target_columns=['TARGET'],
                prediction_length=100,
                id_column='id', timestamp_column='Date',
                context_length=self.context_length
            )

            val_inputs = preprocess.from_data_frame(
                val_df, target_columns=['TARGET'],
                prediction_length=100,
                id_column='id', timestamp_column='Date',
                context_length=self.context_length
            )

            # fine tune the model
            trained_model = self.fine_tuning(
                train_inputs=train_inputs,
                val_inputs=val_inputs,
                save_path=DEFAULT_MODEL.parent,
            )

            return trained_model


    def prepare_data(self, to_prep_df:pd.DataFrame, train:bool=True):

        to_prep_df['id'] = 0
        to_prep_df['Date'] = pd.to_datetime(to_prep_df['Date'])
        to_prep_df['TARGET'] = to_prep_df['price'].shift(1)
        to_prep_df = to_prep_df.bfill()
        to_prep_df = to_prep_df.dropna()

        if not train:

            prep_df = preprocess.from_data_frame(
                to_prep_df,
                target_columns=['TARGET'],
                id_column='id',
                timestamp_column='Date',
                prediction_length=self.prediction_length
            )
            return prep_df

        # divide into train and validation
        validation_len = int(to_prep_df.shape[0] * 0.15)
        train_df = self.prices_df[:-validation_len]
        val_df = self.prices_df[-validation_len:]

        return train_df, val_df


    def fine_tuning(self, prices_df:pd.DataFrame, save_path:str):

        pipeline = Chronos2Pipeline.from_pretrained('amazon/chronos-2', device_map=self.device)

        # load and validate
        prices_df['Date'] = pd.to_datetime(prices_df['Date'])
        prices_df['Ticker'] = prices_df['Ticker'].map({'SPY': 0, 'QQQ': 1})
        prices_df = prices_df.sort_values(by=['Ticker', 'Date'])

        prices_df['TARGET'] = prices_df['Close'].shift(-1)
        prices_df = prices_df.dropna()

        # split data
        train_df, val_df, test_df = self.split_data(prices_df)

        # prepare data before tuning
        train_inputs = preprocess.from_data_frame(
            train_df, target_columns=['TARGET'],
            known_covariates_names=['Close', 'daily_ret', 'y1_vol', 'm1_vol'],
            prediction_length=100,
            id_column='Ticker', timestamp_column='Date'
        )
        
        val_inputs = preprocess.from_data_frame(
            val_df, target_columns=['TARGET'],
            prediction_length=100,
            known_covariates_names=['Close', 'daily_ret', 'y1_vol', 'm1_vol'],
            id_column='Ticker', timestamp_column='Date'
        )

        # tuning
        fine_tuned_model = pipeline.fit(
            inputs=train_inputs,
            validation_inputs=val_inputs,
            prediction_length=100,
            context_length=252,
            finetune_mode='lora',
            num_steps=100,
            learning_rate=1e-5,
            output_dir=save_path,
        )

        # test

        return fine_tuned_model
        

    def onetime_prediction(self):

        chronos_model = self._model_initialization()

        train_df, val_df, test_df = self.split_data(self.prices_df)
        conc_df = pd.concat((train_df, val_df))

        # prepare data before tuning
        train_inputs = preprocess.from_data_frame(
            conc_df, target_columns=['TARGET'],
            known_covariates_names=['Close', 'd_ret', 'y1_vol', 'm1_vol'],
            prediction_length=100,
            id_column='id', timestamp_column='Date'
        )
        
        test_pred = chronos_model.predict_df(
            df=train_inputs,
            id_column='id',
            timestamp_column='Date',
            target=['TARGET'],
            context_length=self.context_length,
            prediction_length=test_df.shape[0],
            freq='D', validate_inputs=False
        )

        y_pred = chronos_model.predict_df(
            test_df, 
            id_column='id',
            timestamp_column='Date',
            target=['TARGET'],
            context_length=self.context_length,
            prediction_length=self.prediction_length,
            freq='D', validate_inputs=False
        )

        prices_test = (test_df, test_pred['predictions'].to_numpy(), test_pred['0.1'], test_pred['0.9'])

        self.visualization(conc_df, prices_test, y_pred)

        
    def visualization(self, prev_data_df:pd.DataFrame, test:tuple, y_pred:pd.DataFrame):

        figure = plt.figure(figsize=(14, 8))

        plt.plot(prev_data_df['Date'][-252:], prev_data_df['portfolio_value'][-252:], lw=1, color='blue', label='1Y Previous Prices')

        # plot test results
        plt.plot(test[0]['Date'], test[0]['portfolio_value'], lw=2, linestyle='--', color='green', label='Test Ground Truth')
        plt.plot(test[0]['Date'], test[1], lw=2, linestyle='--', color='green', label='Test Prices Prediction')
        plt.fill_between(test[0]['Date'], test[2], test[3], alpha=0.2, color='grey', label='Confidence Range')

        # plot estimated path
        plt.plot(y_pred['Date'], y_pred['predictions'], lw=2, linestyle='--', color='red', label='Estimated Prices')
        plt.fill_between(y_pred['Date'], y_pred['0.1'], y_pred['0.9'], alpha=0.2, color='blue', label='Confidence Range EP')

        plt.title('TimeGAN Predictions')
        plt.legend()
        plt.xlabel('Date')
        plt.ylabel('Prices')

        plt.tight_layout()

        OUTPUT_DIR = (
            BASE_DIR / 'imgs' / 'reports'
        )
        plt.savefig(IMG_REPORT_DIR / 'forecast.png')
        plt.close(figure)
