import datetime
import json
import jsonpath

import numpy as np
import pandas as pd
from pandas.tseries import offsets

from mapping.tranformer import Transformer, get_answer, unstack_df, if_question_exist, check_fundratio
from util.mysql_reader import sql_to_df


class T00001(Transformer):
    """
    调查问卷规则指标清洗，只跑一次
    """

    def __init__(self):
        super().__init__()
        self.variables = {
            # 问卷规则
            "poor_health":0, # 健康状况：差
            "bad_habits":0, #是否涉黄、赌博、吸毒、贩毒、酗酒行为：是
            "illegal_fundraising": 0,#是否非法集资、放高利贷行为：是
            "dishonest":0, # 诚实守信：否
            "poor_relationship":0, #人际关系：差
            "not_thrifty" :0,# 勤俭持家：否
            "non_compliant" :0 ,# 遵纪守法：否

            # 调查报告
            "debtasset_cash_asset": 0,  # 资产负债表-货币资金
            "debtasset_receivable_asset": 0,  # 资产负债表-应收账款
            "debtasset_stock_asset": 0,  # 资产负债表-存货
            "debtasset_prepayment_asset": 0,  # 资产负债表-预付账款
            "debtasset_property_price": 0,  # 资产负债表-商品房产
            "debtasset_other_fixed_assets": 0,  # 资产负债表-其他固定资产
            "debtasset_investment_asset": 0,  # 资产负债表-对外投资
            "debtasset_other_cash_asset": 0,  # 资产负债表-其他流动性资产
            "debtasset_total_asset": 0,  # 资产负债表-资产合计
            "debtasset_debt_asset_ratio": 0,  # 资产负债表-资产负债率（问卷拦截：资产负债率）
            "debtasset_credit_debt": 0,  # 资产负债表-征信负债
            "debtasset_external_guar_debt": 0,  # 资产负债表-对外担保
            "debtasset_payable_debt": 0,  # 资产负债表-应付账款
            "debtasset_prereceive_debt": 0,  # 资产负债表-预收账款
            "debtasset_other_debt": 0,  # 资产负债表-其他负债
            "debtasset_total_debt": 0,  # 资产负债表-负债合计
            "debtasset_net_asset": 0,  # 资产负债表-所有者权益；问卷拦截：净资产；额度模型：净资产
            "debtasset_deposit_loan_ratio": 0,  # 资产负债表-销贷比

            "main_income":0,#额度模型：主营收入
            "main_profit":0,#主营利润（交叉检验规则）
            "annual_total_income":0, # 年综合收入
            "family_other_expenses":0, #家庭其他支出（交叉检验规则）
            "annual_total_cost":0, # 年综合成本
            "annual_net_profit":0, # 年净利润;问卷拦截：净利润


            # 命中红色预警
            "hit_red": 0,

            # 额度模型
            "real_estate_residual_value": 0,  # 不动产余值
            "real_estate_asset_ratio": 0,  # 不动产在总资产占比
            "expected_income_current_scale": 0,  # 当前规模预计收入
            "bonus_type": '',  # 加分类型
            "guar_type": '',  # 担保人类型
            "mgr_suggest_limit": 0,  # 客户经理建议额度
            "appply_amo": 0,  # 客户申请额度

            # 定价模型
            "loan_overdue_count_2y": 0,  # 近2年内贷款总逾期次数
            "credit_card_overdue_count_2y": 0,  # 近2年内贷记卡总逾期次数
            "loan_credit_query_3month_cnt": 0,  # 近三个月征信查询机构数
            "unsettled_consume_agency_cnt": 0,  # 消费性贷款在贷机构数
        }

    def _dic_df(self):
        sql = """select * from iqp_survey_subject where survey_no = %(survey_no)s"""
        dic_df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return dic_df

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _pcredit_df(self,cus_no):
        sql = """select * from risk_report_record where cus_no = %(cus_no)s and product_code='07001' order by id desc limit 1"""
        df = sql_to_df(sql, params={'cus_no': cus_no})
        return df

    def _questionnaire_rules(self):
        dic_df=self._dic_df()
        if dic_df.shape[0] > 0:
            self.variables['template_no'] = dic_df['template_no'][0]

        basic_df=self._basic_df()
        if len(basic_df)>0:
            # 主体问卷信息
            question_info_df=basic_df[basic_df['cus_no']==self.origin_data['cusNo']]
            # 健康状况：差
            self.variables['poor_health']=1 if question_info_df[question_info_df['question_no']=='JTQK_HealthStatus']['answer_content'].tolist()[0] in ['重大疾病','部分丧失劳动能力','完全丧失劳动能力'] else 0
            # 是否涉黄、赌博、吸毒、贩毒、酗酒行为：是
            self.variables['bad_habits']=1 if question_info_df[question_info_df['question_no']=='JTQK_IsBadHabits']['answer_content'].tolist()[0]=='是' else 0
            # 是否非法集资、放高利贷行为：是
            self.variables['illegal_fundraising'] = 1 if question_info_df[question_info_df['question_no'] == 'JTQK_IsIllegalActivities']['answer_content'].tolist()[0] == '是' else 0
            # 诚实守信：否
            self.variables['dishonest'] = 1 if question_info_df[question_info_df['question_no'] == 'JTQK_IsKeepPromises']['answer_content'].tolist()[0] == '否' else 0
            # 是否人际关系良好：否
            self.variables['poor_relationship'] = 1 if question_info_df[question_info_df['question_no'] == 'JTQK_IsGoodInterpersonalRelations']['answer_content'].tolist()[0] == '否' else 0
            # 勤俭持家：否
            self.variables['not_thrifty'] = 1 if question_info_df[question_info_df['question_no'] == 'JTQK_IsThrift']['answer_content'].tolist()[0] == '否' else 0
            # 遵纪守法：否
            self.variables['non_compliant'] = 1 if question_info_df[question_info_df['question_no'] == 'JTQK_StayWithinTheLaw']['answer_content'].tolist()[0] == '否' else 0




    def _survey_report(self):
        df = self._basic_df()

        # 资产负债表-货币资金
        asset_cash = get_answer(df, 'GRZCFL_LDZCHBZJ_HalfYearDayAvg')

        #资产负债表-应收账款
        asset_receivable = get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue')

        #资产负债表-存货
        asset_stock = get_answer(df, 'QYZCFL_JYXLDZCCH_PresentValue')


        #资产负债表-预付账款
        asset_prepayment = get_answer(df, 'QYZCFL_JYXLDZCYFZK_PresentValue')

        #资产负债表-商品房产
        property_price=0
        df_fc = df[df['question_no'].isin(
            ['GRZCFL_GDZCFC_Owner', 'GRZCFL_GDZCFC_PresentPrice', 'GRZCFL_GDZCFC_Ratio'])]
        if len(df_fc)>0:
            df_fc_price=list(df_fc[df_fc['question_no']=='GRZCFL_GDZCFC_PresentPrice']['answer_content'])
            df_fc_ratio = list(df_fc[df_fc['question_no']=='GRZCFL_GDZCFC_Ratio']['answer_content'])
            for price,ratio in zip(df_fc_price,df_fc_ratio):
                property_price+=float(price)*float(ratio)

        #资产负债表-其他固定资产
        other_fixed_assets=0



        #资产负债表-对外投资
        investment_asset=get_answer(df, 'GRZCFL_LDZCDWTZ_PresentValue')


        #流动性资产-其他
        other_cash_asset=get_answer(df, 'GRZCFL_LDZCQT_PresentValue')

        #资产合计
        asset_amt=asset_cash + asset_receivable + asset_stock + asset_prepayment + property_price + other_fixed_assets + investment_asset + other_cash_asset

        # 征信负债
        # 个人征信负债
        # 银行负债-经营性贷款
        df1 = df[df['question_no'].isin(['GRFZFL_YHFZJYXDK_LoanAmount',
                                         'GRFZFL_YHFZJYXDK_LoanBalance',
                                         'GRFZFL_YHFZJYXDK_StartDate',
                                         'GRFZFL_YHFZJYXDK_DueDate',
                                         'GRFZFL_YHFZJYXDK_JointLoanMark'])]
        temp_df1 = unstack_df(df1, 'question_no', 'answer_content', 'row_num')
        per_yh_jyxdk = 0
        if temp_df1.shape[0] > 0 and 'GRFZFL_YHFZJYXDK_JointLoanMark' in temp_df1.columns:
            temp_df1[['GRFZFL_YHFZJYXDK_LoanAmount', 'GRFZFL_YHFZJYXDK_LoanBalance']] = temp_df1[[
                'GRFZFL_YHFZJYXDK_LoanAmount', 'GRFZFL_YHFZJYXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
            temp_df1[['GRFZFL_YHFZJYXDK_StartDate', 'GRFZFL_YHFZJYXDK_DueDate', 'GRFZFL_YHFZJYXDK_JointLoanMark']] = \
            temp_df1[[
                'GRFZFL_YHFZJYXDK_StartDate', 'GRFZFL_YHFZJYXDK_DueDate', 'GRFZFL_YHFZJYXDK_JointLoanMark']].fillna('')
            temp_df1['label'] = temp_df1.apply(
                lambda x: x['GRFZFL_YHFZJYXDK_LoanAmount'] + x['GRFZFL_YHFZJYXDK_LoanBalance'] + x[
                    'GRFZFL_YHFZJYXDK_StartDate'] + x['GRFZFL_YHFZJYXDK_DueDate'], axis=1)
            temp_df1_1 = temp_df1[temp_df1['GRFZFL_YHFZJYXDK_JointLoanMark'].isin(
                ['1', '2'])].sort_values(
                by=['GRFZFL_YHFZJYXDK_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
            per_yh_jyxdk = temp_df1_1['GRFZFL_YHFZJYXDK_LoanBalance'].astype(float).sum() + temp_df1[
                ~temp_df1['GRFZFL_YHFZJYXDK_JointLoanMark'].isin(['1', '2'])][
                'GRFZFL_YHFZJYXDK_LoanBalance'].astype(float).sum()
        elif temp_df1.shape[0] > 0 and 'GRFZFL_YHFZJYXDK_JointLoanMark' not in temp_df1.columns:
            per_yh_jyxdk = get_answer(df, 'GRFZFL_YHFZJYXDK_LoanBalance')
        # 非银行机构负债-经营性贷款
        df2 = df[df['question_no'].isin(['GRFZFL_FYHFZJYXDK_LoanAmount',
                                         'GRFZFL_FYHFZJYXDK_LoanBalance',
                                         'GRFZFL_FYHFZJYXDK_StartDate',
                                         'GRFZFL_FYHFZJYXDK_DueDate',
                                         'GRFZFL_FYHFZJYXDK_JointLoanMark'])]
        temp_df2 = unstack_df(df2, 'question_no', 'answer_content', 'row_num')
        per_fyh_jyxdk = 0
        if temp_df2.shape[0] > 0 and 'GRFZFL_FYHFZJYXDK_JointLoanMark' in temp_df2.columns:
            temp_df2[['GRFZFL_FYHFZJYXDK_LoanAmount', 'GRFZFL_FYHFZJYXDK_LoanBalance']] = temp_df2[[
                'GRFZFL_FYHFZJYXDK_LoanAmount', 'GRFZFL_FYHFZJYXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
            temp_df2[['GRFZFL_FYHFZJYXDK_StartDate', 'GRFZFL_FYHFZJYXDK_DueDate', 'GRFZFL_FYHFZJYXDK_JointLoanMark']] = \
            temp_df2[[
                'GRFZFL_FYHFZJYXDK_StartDate', 'GRFZFL_FYHFZJYXDK_DueDate', 'GRFZFL_FYHFZJYXDK_JointLoanMark']].fillna(
                '')
            temp_df2['label'] = temp_df2.apply(
                lambda x: x['GRFZFL_FYHFZJYXDK_LoanAmount'] + x['GRFZFL_FYHFZJYXDK_LoanBalance'] + x[
                    'GRFZFL_FYHFZJYXDK_StartDate'] + x['GRFZFL_FYHFZJYXDK_DueDate'], axis=1)
            temp_df2_1 = temp_df2[temp_df2['GRFZFL_FYHFZJYXDK_JointLoanMark'].isin(
                ['1', '2'])].sort_values(
                by=['GRFZFL_FYHFZJYXDK_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
            per_fyh_jyxdk = temp_df2_1['GRFZFL_FYHFZJYXDK_LoanBalance'].astype(float).sum() + temp_df2[
                ~temp_df2['GRFZFL_FYHFZJYXDK_JointLoanMark'].isin(['1', '2'])][
                'GRFZFL_FYHFZJYXDK_LoanBalance'].astype(float).sum()
        elif temp_df2.shape[0] > 0 and 'GRFZFL_FYHFZJYXDK_JointLoanMark' not in temp_df2.columns:
            per_fyh_jyxdk = get_answer(df, 'GRFZFL_FYHFZJYXDK_LoanBalance')
        # 银行负债-消费性贷款（除房贷、车贷）
        df3 = df[df['question_no'].isin(['GRFZFL_YHFZXFXDK_LoanAmount',
                                         'GRFZFL_YHFZXFXDK_LoanBalance',
                                         'GRFZFL_YHFZXFXDK_StartDate',
                                         'GRFZFL_YHFZXFXDK_DueDate',
                                         'GRFZFL_YHFZXFXDK_JointLoanMark'])]
        temp_df3 = unstack_df(df3, 'question_no', 'answer_content', 'row_num')
        per_yh_xfxdk = 0
        if temp_df3.shape[0] > 0 and 'GRFZFL_YHFZXFXDK_JointLoanMark' in temp_df3.columns:
            temp_df3[['GRFZFL_YHFZXFXDK_LoanAmount', 'GRFZFL_YHFZXFXDK_LoanBalance']] = temp_df3[[
                'GRFZFL_YHFZXFXDK_LoanAmount', 'GRFZFL_YHFZXFXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
            temp_df3[['GRFZFL_YHFZXFXDK_StartDate', 'GRFZFL_YHFZXFXDK_DueDate', 'GRFZFL_YHFZXFXDK_JointLoanMark']] = \
            temp_df3[[
                'GRFZFL_YHFZXFXDK_StartDate', 'GRFZFL_YHFZXFXDK_DueDate', 'GRFZFL_YHFZXFXDK_JointLoanMark']].fillna('')
            temp_df3['label'] = temp_df3.apply(
                lambda x: x['GRFZFL_YHFZXFXDK_LoanAmount'] + x['GRFZFL_YHFZXFXDK_LoanBalance'] + x[
                    'GRFZFL_YHFZXFXDK_StartDate'] + x['GRFZFL_YHFZXFXDK_DueDate'], axis=1)
            temp_df3_1 = temp_df3[temp_df3['GRFZFL_YHFZXFXDK_JointLoanMark'].isin(
                ['1', '2'])].sort_values(
                by=['GRFZFL_YHFZXFXDK_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
            per_yh_xfxdk = temp_df3_1['GRFZFL_YHFZXFXDK_LoanBalance'].astype(float).sum() + temp_df3[
                ~temp_df3['GRFZFL_YHFZXFXDK_JointLoanMark'].isin(['1', '2'])][
                'GRFZFL_YHFZXFXDK_LoanBalance'].astype(float).sum()
        elif temp_df3.shape[0] > 0 and 'GRFZFL_YHFZXFXDK_JointLoanMark' not in temp_df3.columns:
            per_yh_xfxdk = get_answer(df, 'GRFZFL_YHFZXFXDK_LoanBalance')
        # 非银行机构负债-消费性贷款（除房贷、车贷）
        df4 = df[df['question_no'].isin(['GRFZFL_FYHJGFZXFXDK_LoanAmount',
                                         'GRFZFL_FYHJGFZXFXDK_LoanBalance',
                                         'GRFZFL_FYHJGFZXFXDK_StartDate',
                                         'GRFZFL_FYHJGFZXFXDK_DueDate',
                                         'GRFZFL_FYHJGFZXFXDK_JointLoanMark'])]
        temp_df4 = unstack_df(df4, 'question_no', 'answer_content', 'row_num')
        per_fyh_xfxdk = 0
        if temp_df4.shape[0] > 0 and 'GRFZFL_FYHJGFZXFXDK_JointLoanMark' in temp_df4.columns:
            temp_df4[['GRFZFL_FYHJGFZXFXDK_LoanAmount', 'GRFZFL_FYHJGFZXFXDK_LoanBalance']] = temp_df4[[
                'GRFZFL_FYHJGFZXFXDK_LoanAmount', 'GRFZFL_FYHJGFZXFXDK_LoanBalance']].replace(np.nan, '0').replace('',
                                                                                                                   '0')
            temp_df4[
                ['GRFZFL_FYHJGFZXFXDK_StartDate', 'GRFZFL_FYHJGFZXFXDK_DueDate', 'GRFZFL_FYHJGFZXFXDK_JointLoanMark']] = \
            temp_df4[[
                'GRFZFL_FYHJGFZXFXDK_StartDate', 'GRFZFL_FYHJGFZXFXDK_DueDate',
                'GRFZFL_FYHJGFZXFXDK_JointLoanMark']].fillna('')
            temp_df4['label'] = temp_df4.apply(
                lambda x: x['GRFZFL_FYHJGFZXFXDK_LoanAmount'] + x['GRFZFL_FYHJGFZXFXDK_LoanBalance'] + x[
                    'GRFZFL_FYHJGFZXFXDK_StartDate'] + x['GRFZFL_FYHJGFZXFXDK_DueDate'], axis=1)
            temp_df4_1 = temp_df4[temp_df4['GRFZFL_FYHJGFZXFXDK_JointLoanMark'].isin(
                ['1', '2'])].sort_values(
                by=['GRFZFL_FYHJGFZXFXDK_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
            per_fyh_xfxdk = temp_df4_1['GRFZFL_FYHJGFZXFXDK_LoanBalance'].astype(float).sum() + temp_df4[
                ~temp_df4['GRFZFL_FYHJGFZXFXDK_JointLoanMark'].isin(['1', '2'])][
                'GRFZFL_FYHJGFZXFXDK_LoanBalance'].astype(float).sum()
        elif temp_df4.shape[0] > 0 and 'GRFZFL_FYHJGFZXFXDK_JointLoanMark' not in temp_df4.columns:
            per_fyh_xfxdk = get_answer(df, 'GRFZFL_FYHJGFZXFXDK_LoanBalance')
        # 银行负债-消费性贷款（仅房贷、车贷）
        df5 = df[df['question_no'].isin(['GRFZFL_YHFZXFXDKFC_LoanAmount',
                                         'GRFZFL_YHFZXFXDKFC_LoanBalance',
                                         'GRFZFL_YHFZXFXDKFC_StartDate',
                                         'GRFZFL_YHFZXFXDKFC_DueDate',
                                         'GRFZFL_YHFZXFXDKFC_JointLoanMark'])]
        temp_df5 = unstack_df(df5, 'question_no', 'answer_content', 'row_num')
        per_yh_xfxdkfc = 0
        if temp_df5.shape[0] > 0 and 'GRFZFL_YHFZXFXDKFC_JointLoanMark' in temp_df5.columns:
            temp_df5[['GRFZFL_YHFZXFXDKFC_LoanAmount', 'GRFZFL_YHFZXFXDKFC_LoanBalance']] = temp_df5[[
                'GRFZFL_YHFZXFXDKFC_LoanAmount', 'GRFZFL_YHFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace('',
                                                                                                                 '0')
            temp_df5[
                ['GRFZFL_YHFZXFXDKFC_StartDate', 'GRFZFL_YHFZXFXDKFC_DueDate', 'GRFZFL_YHFZXFXDKFC_JointLoanMark']] = \
            temp_df5[[
                'GRFZFL_YHFZXFXDKFC_StartDate', 'GRFZFL_YHFZXFXDKFC_DueDate',
                'GRFZFL_YHFZXFXDKFC_JointLoanMark']].fillna('')
            temp_df5['label'] = temp_df5.apply(
                lambda x: x['GRFZFL_YHFZXFXDKFC_LoanAmount'] + x['GRFZFL_YHFZXFXDKFC_LoanBalance'] + x[
                    'GRFZFL_YHFZXFXDKFC_StartDate'] + x['GRFZFL_YHFZXFXDKFC_DueDate'], axis=1)
            temp_df5_1 = temp_df5[temp_df5['GRFZFL_YHFZXFXDKFC_JointLoanMark'].isin(
                ['1', '2'])].sort_values(
                by=['GRFZFL_YHFZXFXDKFC_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
            per_yh_xfxdkfc = temp_df5_1['GRFZFL_YHFZXFXDKFC_LoanBalance'].astype(float).sum() + temp_df5[
                ~temp_df5['GRFZFL_YHFZXFXDKFC_JointLoanMark'].isin(['1', '2'])][
                'GRFZFL_YHFZXFXDKFC_LoanBalance'].astype(float).sum()
        elif temp_df5.shape[0] > 0 and 'GRFZFL_YHFZXFXDKFC_JointLoanMark' not in temp_df5.columns:
            per_yh_xfxdkfc = get_answer(df, 'GRFZFL_YHFZXFXDKFC_LoanBalance')
        # 非银行机构负债-消费性贷款（仅房贷、车贷）
        df6 = df[df['question_no'].isin(['GRFZFL_FYHJGFZXFXDKFC_LoanAmount',
                                         'GRFZFL_FYHJGFZXFXDKFC_LoanBalance',
                                         'GRFZFL_FYHJGFZXFXDKFC_StartDate',
                                         'GRFZFL_FYHJGFZXFXDKFC_DueDate',
                                         'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark'])]
        temp_df6 = unstack_df(df6, 'question_no', 'answer_content', 'row_num')
        per_fyh_xfxdkfc = 0
        if temp_df6.shape[0] > 0 and 'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark' in temp_df6.columns:
            temp_df6[['GRFZFL_FYHJGFZXFXDKFC_LoanAmount', 'GRFZFL_FYHJGFZXFXDKFC_LoanBalance']] = temp_df6[[
                'GRFZFL_FYHJGFZXFXDKFC_LoanAmount', 'GRFZFL_FYHJGFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace(
                '', '0')
            temp_df6[['GRFZFL_FYHJGFZXFXDKFC_StartDate', 'GRFZFL_FYHJGFZXFXDKFC_DueDate',
                      'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark']] = temp_df6[[
                'GRFZFL_FYHJGFZXFXDKFC_StartDate', 'GRFZFL_FYHJGFZXFXDKFC_DueDate',
                'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark']].fillna('')
            temp_df6['label'] = temp_df6.apply(
                lambda x: x['GRFZFL_FYHJGFZXFXDKFC_LoanAmount'] + x['GRFZFL_FYHJGFZXFXDKFC_LoanBalance'] + x[
                    'GRFZFL_FYHJGFZXFXDKFC_StartDate'] + x['GRFZFL_FYHJGFZXFXDKFC_DueDate'], axis=1)
            temp_df6_1 = temp_df6[temp_df6['GRFZFL_FYHJGFZXFXDKFC_JointLoanMark'].isin(
                ['1', '2'])].sort_values(
                by=['GRFZFL_FYHJGFZXFXDKFC_JointLoanMark'], ascending=True).drop_duplicates('label', keep='first')
            per_fyh_xfxdkfc = temp_df6_1['GRFZFL_FYHJGFZXFXDKFC_LoanBalance'].astype(float).sum() + temp_df6[
                ~temp_df6['GRFZFL_FYHJGFZXFXDKFC_JointLoanMark'].isin(['1', '2'])][
                'GRFZFL_FYHJGFZXFXDKFC_LoanBalance'].astype(float).sum()
        elif temp_df6.shape[0] > 0 and 'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark' not in temp_df6.columns:
            per_fyh_xfxdkfc = get_answer(df, 'GRFZFL_FYHJGFZXFXDKFC_LoanBalance')
        per_credit_debt = per_yh_jyxdk + \
                          per_fyh_jyxdk + \
                          per_yh_xfxdk + \
                          per_fyh_xfxdk + \
                          per_yh_xfxdkfc + \
                          per_fyh_xfxdkfc + \
                          max(get_answer(df, 'GRFZFL_YHFZXYK_UsedQuota') +
                              get_answer(df, 'GRFZFL_YHFZXYK_OverdrawBalance'),
                              get_answer(df, 'GRFZFL_YHFZXYK_HalfYearAvgUsedQuota') +
                              get_answer(df, 'GRFZFL_YHFZXYK_HalfYearAvgOverBalance'))

        # 对外担保负债
        external_guar = get_answer(df, 'GRFZFL_QTFZDWDB_GuaranteeBalance')

        # 应付账款负债
        payable_debt = get_answer(df, 'QYFZFL_JYXFZYFZK_PayAmount')

        # 预收账款负债
        prereceive_debt = get_answer(df, 'QYFZFL_JYXFZYSZK_AdvanceBalance')

        # 其他负债
        other_debt = get_answer(df, 'GRFZFL_QTFZ_DebtBalance')

        debt_amt=per_credit_debt+external_guar*0.5+payable_debt+prereceive_debt+other_debt

        self.variables['debtasset_cash_asset'] = asset_cash
        self.variables['debtasset_receivable_asset'] = asset_receivable
        self.variables['debtasset_stock_asset'] = asset_stock
        self.variables['debtasset_prepayment_asset'] = asset_prepayment
        self.variables['debtasset_property_price'] = property_price
        self.variables['debtasset_other_fixed_assets'] = other_fixed_assets
        self.variables['debtasset_investment_asset'] = investment_asset
        self.variables['debtasset_other_cash_asset'] = other_cash_asset
        self.variables['debtasset_total_asset'] = asset_amt
        self.variables['debtasset_credit_debt'] = per_credit_debt
        self.variables['debtasset_external_guar_debt'] = external_guar
        self.variables['debtasset_payable_debt'] = payable_debt
        self.variables['debtasset_prereceive_debt'] = prereceive_debt
        self.variables['debtasset_other_debt'] = other_debt
        self.variables['debtasset_total_debt'] =debt_amt
        self.variables['debtasset_debt_asset_ratio'] = round(debt_amt / asset_amt, 6) if asset_amt > 0 else 1
        self.variables['debtasset_net_asset']=asset_amt-debt_amt



        #主营收入
        main_income=0
        #主营成本
        main_cost=0
        #政府补贴
        subsidy_money=0
        dic_df = self._dic_df()
        if dic_df.shape[0] > 0:
            template_no = dic_df['template_no'][0]
            if template_no=='N_PLANT':
                #种植-主营收入
                plant_scale=df[df['question_no']=='JYQK_ZZPZ_PlantScale']['answer_content'].to_list()
                plant_production = df[df['question_no'] == 'JYQK_ZZPZ_PlantProduction']['answer_content'].to_list()
                plant_avg_price = df[df['question_no'] == 'JYQK_ZZPZ_PlantAvgPrice']['answer_content'].to_list()
                plant_scale_toal = df[df['question_no'] == 'JYQK_ZZPZ_PlantSaleTotal']['answer_content'].to_list()
                for i,j,k,z in zip(plant_scale,plant_production,plant_avg_price,plant_scale_toal):
                    main_income+=(float(i)*float(j)*float(k)/10000+float(z)/10000)/2

                #种植-政府补贴
                subsidy_money = get_answer(df, 'JYQK_ZZPZ_SubsidyMoney')

                #种植-主营成本
                break_even = df[df['question_no'] == 'JYQK_ZZPZ_BreakEven']['answer_content'].to_list()
                for i,j in zip(plant_avg_price,break_even):
                    main_cost+=float(i)*float(j)/10000

            elif template_no=='N_BREED':
                breed_last_sale_scale = df[df['question_no'] == 'JYQK_YZPZ_BreedLastSaleScale']['answer_content'].to_list()
                breed_avg_weight = df[df['question_no'] == 'JYQK_YZPZ_BreedAvgWeight']['answer_content'].to_list()
                breed_recent_three_price = df[(df['question_no'].isin(['JYQK_YZPZ_BreedRecentThreePrice','JYQK_YZPZ_BreedRecentThreePriceJin'])) & (df['answer_content']!='')]['answer_content'].to_list()
                breed_last_sale_total = df[df['question_no'] == 'JYQK_YZPZ_BreedSaleTotal']['answer_content'].to_list()
                breed_even = df[(df['question_no'].isin(['JYQK_YZPZ_BreakEven','JYQK_YZPZ_BreakEvenPerHead'])) & (df['answer_content']!='')]['answer_content'].to_list()
                breed_sale_unit = df[df['question_no'] == 'JYQK_YZPZ_BreedSaleUnit']['answer_content'].to_list()
                breed_unit = df[df['question_no'] == 'JYQK_YZPZ_BreedUnit']['answer_content'].to_list()

                for i,j,k,z,w,o,q in zip(breed_last_sale_scale,breed_avg_weight,breed_recent_three_price,breed_last_sale_total,breed_even,breed_sale_unit,breed_unit):
                    i,k,z,w=float(i),float(k),float(z),float(w)
                    if q=='头' and o=='斤':

                        # 养殖-主营收入
                        main_income +=(i*float(j)*k/10000+z/10000)/2
                        # 养殖-主营成本
                        main_cost += i*float(j)*w/10000
                    else:
                        main_income += (i * k / 10000 + z/10000) / 2
                        main_cost += i*w/10000

                # 养殖-政府补贴
                subsidy_money = get_answer(df, 'JYQK_YZPZ_SubsidyMoney')

            elif template_no=='N_COMMERCE':
                #商贸-主营收入
                main_income=get_answer(df, 'JYQK_TOneYearSalesVolume')/10000
                #商贸-主营成本
                main_cost=get_answer(df, 'JYQK_TOneYearComprehensiveCost')/10000
            else:
                # 上班-主营收入
                main_income = get_answer(df, 'JYQK_VerifyYearIncome')/10000

            # 家庭其他收入
            household_other_income = get_answer(df, 'JYQK_OtherIncomeMoney')

            #主营收入
            self.variables['main_income']=main_income
            #主营利润
            self.variables['main_profit']=main_income-main_cost
            # 年综合收入=主营收入+政府补贴+家庭其他收入
            self.variables['annual_total_income'] = main_income + subsidy_money/10000 + household_other_income/10000

            #家庭其他年支出
            family_other_expenses_df=df[df['question_no'].isin(['JYQK_FamEduCost','JYQK_FamMedicalCost','JYQK_FamDailyCost','JYQK_FamPersonalDebtCost','JYQK_FamOtherCost'])]
            family_other_expenses_df['answer_content']=family_other_expenses_df['answer_content'].astype('float')
            family_other_expenses=sum(family_other_expenses_df['answer_content'].to_list())
            self.variables['family_other_expenses']=family_other_expenses

            #征信中还款
            annual_debt=0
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
                        order by id desc
                '''
            df = sql_to_df(sql, params={"app_no": self.full_msg['strategyParam']['operaNo']},
                           db='defensor')  # 查询到个人的征信指标
            if len(df) > 0:
                for index, row in df.iterrows():
                    df['idno'] = jsonpath.jsonpath(json.loads(row['resp']), "$.subject[0].queryData.idno")
                    df['name'] = jsonpath.jsonpath(json.loads(row['resp']), "$.subject[0].queryData.name")
                    df['annual_debt'] = jsonpath.jsonpath(json.loads(row['resp']),
                                                                            "$.subject[0].queryData.strategyInputVariables.annual_debt")
                df=df.drop_duplicates(subset=['idno'])
                if len(df)>0:
                    annual_debt=sum(df['annual_debt'])/10000




            #年综合支出=主营成本+家庭其他年支出+征信中还款
            self.variables['annual_total_cost']=main_cost+family_other_expenses/10000+annual_debt
            self.variables['annual_net_profit']=self.variables['annual_total_income']-self.variables['annual_total_cost']

    def _quota_model_var(self):
        df=self._basic_df()
        if len(df)>0:
            # 不动产余值
            net_value = df[df['question_no'] == 'GRZCFL_GDZCFC_NetValue']['answer_content'].to_list()
            ratio = df[df['question_no'] == 'GRZCFL_GDZCFC_Ratio']['answer_content'].to_list()
            for i,j in zip(net_value,ratio):
                self.variables['real_estate_residual_value']+=float(i)*float(j)

            #不动产在总资产占比
            if self.variables['debtasset_total_asset']!=0:
                self.variables['real_estate_asset_ratio']=self.variables['debtasset_property_price']/self.variables['debtasset_total_asset']

            #当前规模预计收入
            if self.variables['template_no']=='N_BREED':
                basic_df = self._basic_df()
                breed_scale = df[df['question_no'] == 'JYQK_YZPZ_BreedScale']['answer_content'].to_list()
                breed_last_total_scale = df[df['question_no'] == 'JYQK_YZPZ_BreedLastTotalScale']['answer_content'].to_list()
                ratio=sum([float(i)/float(j) for i,j in zip(breed_scale,breed_last_total_scale)])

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

            self.variables['appply_amo']=self.origin_data['applyAmo']/10000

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
        if self.full_msg['strategyParam']['productCode']=='10001':
            self._questionnaire_rules()
            self._quota_model_var()
        self._survey_report()
