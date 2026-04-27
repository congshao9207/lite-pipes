import datetime
import json
import jsonpath

import numpy as np
import pandas as pd
from pandas.tseries import offsets

from mapping.tranformer import Transformer, get_answer, unstack_df, if_question_exist, check_fundratio
from util.mysql_reader import sql_to_df


class T00004(Transformer):
    """
    额度模型、定价模型指标清洗，只跑一次
    """

    def __init__(self):
        super().__init__()
        self.variables = {
            #命中红色预警
            "hit_red":0,

            #额度模型
            "real_estate_residual_value":0,#不动产余值
            "real_estate_asset_ratio":0, #不动产在总资产占比
            "expected_income_current_scale":0,#当前规模预计收入
            "bonus_type":'', #加分类型
            "guar_type":'',#担保人类型
            "mgr_suggest_limit":0,#客户经理建议额度
            "appply_amo":0, #客户申请额度

            #定价模型
            "loan_overdue_count_2y":0,#近2年内贷款总逾期次数
            "credit_card_overdue_count_2y":0, #近2年内贷记卡总逾期次数
            "loan_credit_query_3month_cnt":0, #近三个月征信查询机构数
            "unsettled_consume_agency_cnt":0,#消费性贷款在贷机构数
        }

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _quota_model_var(self):
        df=self._basic_df()
        if len(df)>0:
            # 不动产余值
            net_value = df[df['question_no'] == 'GRZCFL_GDZCFC_NetValue']['answer_content'].to_list()
            ratio = df[df['question_no'] == 'GRZCFL_GDZCFC_Ratio']['answer_content'].to_list()
            for i,j in zip(net_value,ratio):
                self.variables['real_estate_residual_value']+=float(i)*float(j)

            #不动产在总资产占比
            self.variables['real_estate_asset_ratio']=self.variables['debtasset_property_price']/self.variables['debtasset_total_asset']

            #当前规模预计收入
            if self.variables['template_no']=='N_BREED':
                basic_df = self._basic_df()
                breed_scale = df[df['question_no'] == 'JYQK_YZPZ_BreedScale']['answer_content'].to_list()
                breed_last_total_scale = df[df['question_no'] == 'JYQK_YZPZ_BreedLastTotalScale']['answer_content'].to_list()
                ratio=sum([i/j for i,j in zip(breed_scale,breed_last_total_scale)])

                self.variables['expected_income_current_scale']=ratio*self.variables['main_income']

            #加分类型
            self.variables['bonus_type']=df[df['question_no']=='JTQK_BonusType']['answer_content'].to_list()[0]

            #担保人类型
            if df[df['question_no'] == 'DBXX_DBGS'].shape[0]>0:
                self.variables['guar_type']='担保公司'
            elif df[df['question_no'].isin(['DBXX_BZQY','DBXX_BZR'])].shape[0]>0:
                self.variables['guar_type'] = '第三方独立担保人'
            else:
                pass

            #客户经理建议额度
            sql='''
                select jyed from rp_subject_info where opera_no = %(opera_no)s
            '''
            df_rp=sql_to_df(sql,params={'opera_no':self.full_msg['strategyParam']['operaNo']})
            if pd.isna(df_rp.iloc[0,0]):
                self.variables['mgr_suggest_limit']=0
            else:
                self.variables['mgr_suggest_limit'] = df_rp.iloc[0,0]

            self.variables['appply_amo']=self.origin_data['applyAmo']

    def price_model(self):
        # 判断借款人分层初筛报告是否有橙色预警, 拦截：04002，报告：03002
        sql_risk = '''
                    select final_result from risk_report_record 
                    where product_code = '03002' and request_status='DONE' 
                    and out_apply_no = %(out_apply_no)s and relation = 'MAIN' order by id desc limit 1
                '''
        df_risk = sql_to_df(sql=sql_risk, params={"out_apply_no": self.full_msg.get('strategyParam').get('operaNo')})
        if not df_risk.empty:
            chushai_final_result = df_risk['final_result'].tolist()[0]
            # 初筛拦截结果
            self.variables['hit_red'] =1 if chushai_final_result=="D" else 0

        # 判断借款人征信报告是否有橙色预警，个人征信,企业征信、融合征信 拦截：'07002','07004' 报告：'07001','07003','07009'
        sql_credit = '''
                                    select final_result,cus_no from risk_report_record where product_code in ('07001','07003','07009')  and request_status='DONE' and out_apply_no = %(out_apply_no)s and relation_desc!='担保人' 
                                '''
        df_credit = sql_to_df(sql=sql_credit, params={"out_apply_no": self.full_msg.get('strategyParam').get('operaNo')})

        if not df_credit.empty:
            per_credit_final_result = df_credit['final_result'].tolist()
            self.variables['hit_red'] = 1 if 'D' in per_credit_final_result else 0


        sql = '''
                        SELECT id,
                            resp
                            FROM biz_strategy_request
                            WHERE report_req_no IN (
                            SELECT report_req_no FROM report_request WHERE product_code='07001' 
                            AND out_apply_no = %(app_no)s AND request_status='DONE' 
                            )
                            AND product_code = '07001'
                            AND data_type = 'STRATEGY_RESULT'
                            order by id desc limit 1
                    '''
        df = sql_to_df(sql, params={"app_no": self.full_msg['strategyParam']['operaNo']},
                       db='defensor')  # 查询到个人的征信指标
        if len(df) > 0:
            df['idno'] = jsonpath.jsonpath(json.loads(df['resp'][0]), "$.subject[0].queryData.idno")
            df['name'] = jsonpath.jsonpath(json.loads(df['resp'][0]), "$.subject[0].queryData.name")
            df['loan_overdue_count_2y'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                                         "$.subject[0].queryData.strategyInputVariables.loan_overdue_count_2y")
            df['credit_card_overdue_count_2y'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                                       "$.subject[0].queryData.strategyInputVariables.credit_card_overdue_count_2y")
            df['loan_credit_query_3month_cnt'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                             "$.subject[0].queryData.strategyInputVariables.loan_credit_query_3month_cnt")
            df['unsettled_consume_agency_cnt'] = jsonpath.jsonpath(json.loads(df['resp'][0]),
                                                                   "$.subject[0].queryData.strategyInputVariables.unsettled_consume_agency_cnt")

            df = df[df['name'] == self.user_name]
            if len(df) > 0:
                df = df.drop_duplicates(subset=['idno'], keep='last')
                for index, value in df.iloc[0, 2:].items():
                    self.variables[index] = value

    def transform(self):
        self._quota_model_var()
