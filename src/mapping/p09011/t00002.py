import datetime
import json
import jsonpath

import numpy as np
import pandas as pd
from pandas.tseries import offsets

from mapping.tranformer import Transformer, get_answer, unstack_df, if_question_exist, check_fundratio
from util.mysql_reader import sql_to_df


class T00002(Transformer):
    """
    交叉检验规则指标清洗，只跑一次
    """

    def __init__(self):
        super().__init__()
        self.variables = {
            # 交叉检验规则
            "work_experience_years":0, #从业年限
            "plant_loss":0, #主营业种植业有亏损
            "plant_price_fluctuation":0, #主营种植行业市场价格波动
            "farming_loss":0, # 主营养殖行业有亏损
            "breeding_price_fluctuation":0,# 主营养殖行业市场价格波动
        }

    def _dic_df(self):
        sql = """select * from iqp_survey_subject where survey_no = %(survey_no)s"""
        dic_df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return dic_df

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _cross_check_rule(self):
        dic_df = self._dic_df()
        if dic_df.shape[0] > 0:
            self.variables['template_no'] = dic_df['template_no'][0]
        else:
            return
        df=self._basic_df()
        if len(df)>0:
            # 从业年限
            self.variables['work_experience_years']=float(df[df['question_no']=='DKGK_OperateLimit']['answer_content'].tolist()[0])

            if self.variables['template_no']=='N_PLANT':
                # 主营业种植业有亏损
                plant_avg_price_total=get_answer(df,"JYQK_ZZPZ_PlantAvgPrice")
                break_even_total = get_answer(df, "JYQK_ZZPZ_BreakEven")
                self.variables['plant_loss']=plant_avg_price_total-break_even_total

                # 主营种植行业市场价格波动
                plant_scale = df[df['question_no'] == 'JYQK_ZZPZ_PlantScale']['answer_content'].to_list()
                plant_production = df[df['question_no'] == 'JYQK_ZZPZ_PlantProduction']['answer_content'].to_list()
                plant_avg_price = df[df['question_no'] == 'JYQK_ZZPZ_PlantAvgPrice']['answer_content'].to_list()
                plant_scale_toal = df[df['question_no'] == 'JYQK_ZZPZ_PlantSaleTotal']['answer_content'].to_list()
                for i, j, k, z in zip(plant_scale, plant_production, plant_avg_price, plant_scale_toal):
                    self.variables['plant_price_fluctuation']=max(abs((float(i)*float(j)*float(k)-float(z))/float(z)),self.variables['plant_price_fluctuation'])

            if self.variables['template_no']=='N_BREED':
                # 主营养殖行业有亏损
                breed_recent_three_price = df[(df['question_no'].isin(['JYQK_YZPZ_BreedRecentThreePrice','JYQK_YZPZ_BreedRecentThreePriceJin'])) & (df['answer_content']!='')]['answer_content'].to_list()
                break_even = df[(df['question_no'].isin(['JYQK_YZPZ_BreakEven','JYQK_YZPZ_BreakEvenPerHead'])) & (df['answer_content']!='')]['answer_content'].to_list()
                for i,j in zip(breed_recent_three_price,break_even):
                    self.variables['farming_loss']=min(float(i)-float(j),self.variables['farming_loss'])

                # 主营养殖行业市场价格波动
                breed_last_sale_scale = df[df['question_no'] == 'JYQK_YZPZ_BreedLastSaleScale']['answer_content'].to_list()
                breed_avg_weight = df[df['question_no'] == 'JYQK_YZPZ_BreedAvgWeight']['answer_content'].to_list()
                breed_last_sale_total = df[df['question_no'] == 'JYQK_YZPZ_BreedLastSaleTotal']['answer_content'].to_list()
                for i,j,k,z in zip(breed_last_sale_scale,breed_avg_weight,breed_recent_three_price,breed_last_sale_total):
                    self.variables['breeding_price_fluctuation']=max(abs((float(i)*float(j)*float(k)-float(z))/float(z)),self.variables['breeding_price_fluctuation'])




    def transform(self):
        self._cross_check_rule()
