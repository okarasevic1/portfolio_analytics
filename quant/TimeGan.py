import pandas as pd
from chronos.chronos2 import preprocess, Chronos2Pipeline
from chronos.chronos2.trainer import EvaluateAndSaveFinalStepCallback
import os
from pathlib import Path


class TimeGan:

    def __init__(self, context_length:int, prediction_length:int, data_frame:pd.DataFrame):
        self.context_length = context_length
        self.prediction_length = prediction_length
        self.prices_df = self.load_data(data_frame)


    def load_data(self, prices_df:pd.DataFrame) -> pd.DataFrame:

        prices_df['Date'] = pd.to_datetime(prices_df['Date'])
        prices_df['id'] = 0

        prices_df['returns'] = prices_df['Close'].pct_change()
        prices_df['TARGET'] = prices_df['Close'].shift(-1)
        prices_df = prices_df.dropna()

        prices_df = prices_df.sort_values(by=['Date'])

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

        model_path = Path('models/chronos-2-finetuned/finetuned/finetuned-ckpt')

        if model_path.exists():
            # Load fine-tuned models 
            finetuned_mdl = Chronos2Pipeline.from_pretrained(model_path)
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
            fine_tuned_model = self.fine_tuning(
                train_inputs=train_inputs,
                val_inputs=val_inputs,
                save_path=model_path.strip('models/chronos-2-finetuned/finetuned/')
            )

            return fine_tuned_model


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


    def fine_tuning(self, train_inputs:pd.DataFrame, val_inputs:pd.DataFrame, save_path:str):

        pipeline = Chronos2Pipeline.from_pretrained('amazon/chronos-2')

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

        return fine_tuned_model
        

    def onetime_prediction(self, prev_returns:pd.DataFrame):

        chronos_model = self._model_initialization()

        train_df, val_df, test_data = self.split_data(self.prices_df)
        conc_df = pd.concat((train_df, val_df))

        y_pred = chronos_model.predict_df(
            df=conc_df,
            id_column='id',
            timestamp_column='Date',
            target=['TARGET'],
            context_length=self.context_length,
            prediction_length=self.prediction_length,
            freq='D'
        )

        return y_pred

        
    def visualization(self):
        pass
