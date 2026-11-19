import pandas as pd
from chronos import Chronos2Pipeline
from chronos.chronos2 import preprocess
import os

class TimeGan:

    def __init__(self, context_length:int, prediction_length:int, data_frame:pd.DataFrame):
        self.context_length = context_length
        self.prediction_length = prediction_length
        self.df = data_frame
        self.pipeline = Chronos2Pipeline()
        self.model = self._model_initialization()


    def _model_initialization(self):

        model_path = '/Users/okarasevic1/Documents/PortfolioAnalyzer/models/timeseries_ft_model'

        if os.path.exists(model_path):
            # Load fine-tuned models 
            model = self.pipeline.from_pretrained(
                model_path
            )

            return model
        else:
            # fine tune the model

            # prepare data
            self.df['id'] = 0
            self.df['Date'] = pd.to_datetime(self.df['Date'])
            self.df['TARGET'] = self.df['price'].shift(1)
            self.df = self.df.dropna()

            # divide into train and validation
            validation_len = int(self.df.shape[0] * 0.1)
            train_df = self.df[:-validation_len]
            val_df = self.df[-validation_len:]

            prep_train_df = preprocess.from_data_frame(
                df=train_df,
                target_columns=['TARGET'],
                prediction_length=self.prediction_length,
                id_column='id',
                timestamp_column='Date'
            )

            prep_val_df = preprocess.from_data_frame(
                df=val_df,
                target_columns=['TARGET'],
                prediction_length=self.prediction_length,
                id_column='id',
                timestamp_column='Date',
            )

            fine_tuned_model = self.fine_tuning(
                train_df=prep_train_df,
                val_df=prep_val_df,
                save_path=model_path.strip('timeseries_ft_model')
            )

            return fine_tuned_model


    def fine_tuning(self, train_df:pd.DataFrame, val_df:pd.DataFrame, save_path:str):

        fine_tuned_model = self.pipeline.fit(
            inputs=train_df,
            validation_inputs=val_df,
            prediction_length=self.prediction_length,
            context_length=self.context_length,
            num_steps=500,
            learning_rate=1e-5,
            finetuned_ckpt_name='timeseries_ft_model',
            output_dir=save_path
        )

        return fine_tuned_model
        

    def onetime_prediction(self, df:pd.DataFrame):
        pass


    def prediction_loop(self): 
        pass
