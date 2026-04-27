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
            "net_profit_value": 0,  # 净利润，根据损益简表计算
            "net_asset": 0,  # 净资产
            "high_debt_asset_ratio": 0,  # 资产负债率
            "guarantee_liability_amount": 0,  # 对外担保负债金额
            "financial_institution_loan_total": 0,  # 金融机构贷款总额，计算销贷比分子
            "sale_amt_clean": 0,  # 去年销售额，计算销贷比分母
            "house_value": 0,  # 个人房产总额
            "if_bank_statement_report": 0,  # 是否存在成功解析的流水报告，0-存在，1-不存在
            "if_ent_credit_report": 0,  # 是否存在企业征信，0-存在，1-不存在
            "related_industries": 0,  # 关联企业相关涉及行业数量
            "external_invest_amt": 0,  # 对外投资金额
            "if_credit": 0,  # 是否为信用贷款，0-不是，1-是
            "credit_main_age": 0,  # 信用贷款，借款人年龄
            "credit_debt_asset_ratio": 0,  # 信用贷款，资产负债率
            "credit_house_net_value": 0,  # 信用贷款，房产净值（包含纳入担保的强关联关系）
            "deposit_amt_6m": 0,  # 信用贷款，计算存贷比分子

            # 调查报告拦截指标
            "asset_debt_ratio_report": 1,  # 资产负债率
            "rel_repay_debt_amt_report": 0,  # 对外担保负债金额
            "sale_loan_ratio_report": 1,  # 销贷比
            # 流动资金需求测算表指标
            'flowincome_T1_sale_amt': 0,  # 流动资金需求测算表-上年度销售收入
            'flowincome_T1_net_profit_ratio': 0,  # 流动资金需求测算表-上年度销售利润率
            'flowincome_T0_sale_amt': 0,  # 流动资金需求测算表-预计T年营业额
            'flowincome_own_income': 0,  # 流动资金需求测算表-借款人自有资金
            'flowincome_now_flowable': 0,  # 流动资金需求测算表-现有流动资金贷款
            'flowincome_receivable': 0,  # 流动资金需求测算表-应收账款+应收票据
            'flowincome_prepayment': 0,  # 流动资金需求测算表-预付账款
            'flowincome_stock': 0,  # 流动资金需求测算表-存货
            'flowincome_payable': 0,  # 流动资金需求测算表-应付账款
            'flowincome_prereceive': 0,  # 流动资金需求测算表-预收账款
            'flowincome_extra_flowable_limit': 0,  # 流动资金需求测算表-新增流动资金贷款额度(未计算:其他渠道提供的营运资金)
            # 调查报告
            "profitloss_sale_amt": 0,  # 损益简表-年营业额
            "profitloss_flexible_cost": 0,  # 损益简表-营业可变成本
            "profitloss_gross_profit_amt": 0,  # 损益简表-毛利润
            "profitloss_gross_profit_ratio": 0,  # 损益简表-毛利润率
            "profitloss_fixed_cost": 0,  # 损益简表-营业固定成本
            "profitloss_other_cost": 0,  # 损益简表-其他支出
            "profitloss_other_income": 0,  # 损益简表-其他收入
            "profitloss_net_profit_amt": 0,  # 损益简表-净利润
            "profitloss_net_profit_ratio": 0,  # 损益简表-净利润率
            "debtasset_cash_asset": 0,  # 资产负债表-货币资金
            "debtasset_receivable_asset": 0,  # 资产负债表-应收账款
            "debtasset_stock_asset": 0,  # 资产负债表-存货
            "debtasset_prepayment_asset": 0,  # 资产负债表-预付账款
            "debtasset_fixed_asset": 0,  # 资产负债表-固定资产
            "debtasset_investment_asset": 0,  # 资产负债表-对外投资
            "debtasset_other_cash_asset": 0,  # 资产负债表-其他流动性资产
            "debtasset_total_asset": 0,  # 资产负债表-资产合计
            "debtasset_debt_asset_ratio": 0,  # 资产负债表-资产负债率
            "debtasset_credit_debt": 0,  # 资产负债表-征信负债
            "debtasset_external_guar_debt": 0,  # 资产负债表-对外担保
            "debtasset_payable_debt": 0,  # 资产负债表-应付账款
            "debtasset_prereceive_debt": 0,  # 资产负债表-预收账款
            "debtasset_other_debt": 0,  # 资产负债表-其他负债
            "debtasset_total_debt": 0,  # 资产负债表-负债合计
            "debtasset_net_asset": 0,  # 资产负债表-所有者权益
            "debtasset_deposit_loan_ratio": 0  # 资产负债表-销贷比
        }

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _dic_df(self):
        sql = """select * from iqp_survey_subject where survey_no = %(survey_no)s"""
        dic_df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return dic_df

    def _credit_df(self):
        sql = """select * from credit_query_record where opera_no = %(app_no)s"""
        credit_df = sql_to_df(sql, params={'app_no': self.full_msg['strategyParam']['operaNo']})
        return credit_df

    # def _check_has_lite_income(self):
    #     sql = """select * from trans_file_info as tfi
    #     left join cus_rel_account as cra on tfi.cus_rel_account_id = cra.id
    #     where cra.out_apply_no = %(app_no)s
    #     and cus_rel_no = %(cus_no)s and process_status='DONE' AND verify_status='SUCCESS'
    #     """
    #     check_df = sql_to_df(sql, params={'app_no': self.full_msg['strategyParam']['operaNo'], 'cus_no': self.origin_data['cusNo']})
    #     if check_df.empty:
    #         self.variables['if_bank_statement_report'] = 1

    def _related_industry(self):
        sql1 = '''
                        SELECT report_req_no
                            FROM risk_report_record
                            WHERE relation = 'MAIN'
                            and product_code = '03002'
                            and request_status = 'DONE'
                            and out_apply_no = %(app_no)s
                            order by id desc limit 1
                        '''
        df1 = sql_to_df(sql1, params={"app_no": self.full_msg['strategyParam']['operaNo']})
        if len(df1) > 0:
            report_req_no = df1['report_req_no'].to_list()[0]
            sql2 = '''
                    SELECT resp
                        FROM biz_strategy_request
                        WHERE report_req_no = %(report_req_no)s
                        AND product_code = '03002'
                        AND data_type = 'STRATEGY_RESULT'
                        order by id desc limit 1
                    '''
            industry_df = sql_to_df(sql2, params={"report_req_no": report_req_no}, db='defensor')
            if len(industry_df) > 0:
                industry_df['industries'] = jsonpath.jsonpath(
                    json.loads(industry_df['resp'].to_list()[0]),
                    "$.commonDetail.black.black_related_industry_cnt") if jsonpath.jsonpath(
                    json.loads(industry_df['resp'].to_list()[0]),
                    "$.commonDetail.black.black_related_industry_cnt") != False else 0
            else:
                industry_df = pd.DataFrame()
        else:
            industry_df = pd.DataFrame()
        return industry_df

    def _check_fundratio(self):
        '''
        # 业务相关持股比例（工商数据）
        '''
        sql = '''
        SELECT report_req_no,created_date,
            resp
            FROM biz_strategy_request
            WHERE report_req_no IN (
            SELECT report_req_no FROM report_request WHERE product_code='03002' 
             AND request_status='DONE' 
             and OUT_APPLY_NO=%(app_no)s
            )
            AND product_code = '03002'
            AND data_type = 'STRATEGY_RESULT'
            order by created_date desc limit 1
        '''
        basic_share_df = sql_to_df(sql, params={'app_no': self.full_msg['strategyParam']['operaNo']}, db='defensor')
        basic_share_df['basic_share_ent_name'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),
                                                                   "$.commonDetail.basic.basic_share_ent_name") if jsonpath.jsonpath(
            json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_ent_name") != False else None
        basic_share_df['basic_share_funded_ratio'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),
                                                                       "$.commonDetail.basic.basic_share_funded_ratio") if jsonpath.jsonpath(
            json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_funded_ratio") != False else None
        basic_share_df['basic_share_holder_name'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),
                                                                      "$.commonDetail.basic.basic_share_holder_name") if jsonpath.jsonpath(
            json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_holder_name") != False else None
        basic_share_df = pd.DataFrame({'basic_share_ent_name': basic_share_df['basic_share_ent_name'][0],
                                       'basic_share_funded_ratio': basic_share_df['basic_share_funded_ratio'][0],
                                       'basic_share_holder_name': basic_share_df['basic_share_holder_name'][0]})
        return basic_share_df

    def _check_fundratio1(self):
        '''
        # 业务相关持股比例（工商数据）
        '''
        sql1 = '''
                        SELECT report_req_no
                            FROM risk_report_record
                            WHERE relation = 'MAIN'
                            and product_code = '03002'
                            and request_status = 'DONE'
                            and out_apply_no = %(app_no)s
                            order by id desc limit 1
                        '''
        df1 = sql_to_df(sql1, params={"app_no": self.full_msg['strategyParam']['operaNo']})
        if len(df1) > 0:
            report_req_no = df1['report_req_no'].to_list()[0]
            sql2 = '''
                    SELECT resp
                        FROM biz_strategy_request
                        WHERE report_req_no = %(report_req_no)s
                        AND product_code = '03002'
                        AND data_type = 'STRATEGY_RESULT'
                        order by id desc limit 1
                    '''
            basic_share_df = sql_to_df(sql2, params={"report_req_no": report_req_no}, db='defensor')
            basic_share_df['basic_share_ent_name'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),
                                                                       "$.commonDetail.basic.basic_share_ent_name") if jsonpath.jsonpath(
                json.loads(basic_share_df['resp'][0]), "$.commonDetail.basic.basic_share_ent_name") != False else None
            basic_share_df['basic_share_funded_ratio'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),
                                                                           "$.commonDetail.basic.basic_share_funded_ratio") if jsonpath.jsonpath(
                json.loads(basic_share_df['resp'][0]),
                "$.commonDetail.basic.basic_share_funded_ratio") != False else None
            basic_share_df['basic_share_holder_name'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),
                                                                          "$.commonDetail.basic.basic_share_holder_name") if jsonpath.jsonpath(
                json.loads(basic_share_df['resp'][0]),
                "$.commonDetail.basic.basic_share_holder_name") != False else None
            basic_share_df = pd.DataFrame({'basic_share_ent_name': basic_share_df['basic_share_ent_name'][0],
                                           'basic_share_funded_ratio': basic_share_df['basic_share_funded_ratio'][0],
                                           'basic_share_holder_name': basic_share_df['basic_share_holder_name'][0]})
            return basic_share_df

    def _survey_info(self):
        df = self._basic_df()
        dic_df = self._dic_df()
        credit_df = self._credit_df()
        related_df = self._related_industry()
        if len(related_df) > 0:
            self.variables['related_industries'] = related_df['industries'].to_list()[0]
        industry = dic_df['template_no'].to_list()[0]
        self.variables['template_no'] = industry
        if_guar = dic_df['exist_guarantee'].to_list()[0]
        if_coll = dic_df['exist_collateral'].to_list()[0]
        if_com_apply = df[(df['question_no'] == 'DKGK_MainEnterprise') & (df['answer_content'] != '')][
            'answer_content'].to_list()
        fundratio = get_answer(df, 'JYLS_MainAndSpouseShareholdingRatio') if len(if_com_apply) > 0 else 1
        if df.shape[0] > 0:
            # 货币资金 = 个人资产 流动资产-货币资金：近6个月日均 + 企业资产 经营性流动资产-货币资金：近6个月日均*B模块 实际持股份额
            asset_cash = get_answer(df, 'GRZCFL_LDZCHBZJ_HalfYearDayAvg') + \
                         get_answer(df, 'QYZCFL_JYXLDZCHBZJ_HalfYearDayAvg') * fundratio

            # 应收账款 = G模块 sum(企业资产 经营性流动资产-应收账款：现值 *B模块 实际持股份额)
            asset_receivable = get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue') * fundratio

            # 存货 = G模块 sum(企业资产 经营性流动资产-存货：现值*B模块 实际持股份额)
            asset_stock = get_answer(df, 'QYZCFL_JYXLDZCCH_PresentValue') * fundratio

            # 预付账款 = G模块 sum(经营性流动资产-预付账款（含项目保证金）：现值)*B模块 实际持股份额)
            asset_prepayment = get_answer(df, 'QYZCFL_JYXLDZCYFZK_PresentValue') * fundratio

            # 固定资产 = G模块 sum(公司资产【固定资产-土地：所占比例*现值 + 固定资产-厂房：所占比例*现值 + 固定资产-房产：所占比例*现值 +
            # 固定资产-设备：现值 + 固定资产-车辆：现值 + 固定资产-其他：现值）】*("产权人"对应的实际持股份额)+
            # 个人资产【固定资产-房产(含自建房(有产证))：所占比例*现值 + 固定资产-汽车：现值 】)
            query_data = self.full_msg['strategyParam']['queryData']
            app_no = self.full_msg['strategyParam']['operaNo']
            basic_share_df = self._check_fundratio1()
            target_list = []
            for data in query_data:
                types = data.get("surveyType")
                name = data.get("name") if types is None or types == 'T0' else ''
                # name = data.get("name")
                target_list.append(name)
            asset_fixed = 0
            house_value = 0
            real_estate_amt = 0
            ent_credit_cnt = 0
            # basic_share_df = self._check_fundratio()
            for data in query_data:
                name = data.get("name")
                types = data.get("surveyType")
                user_type = data.get("userType")
                relation = data.get("relation")
                if user_type == 'COMPANY' and types is None and types == 'T0' and name not in credit_df[
                    'cus_name'].to_list():
                    ent_credit_cnt += 1
                # fund_ratio = data.get("fundratio") if user_type == 'COMPANY' and relation != 'GUARANTOR' and data.get("fundratio") is not None else 0
                value1 = 0
                value2 = 0
                value3 = 0
                value4 = 0
                value5 = 0
                value6 = 0
                value7 = 0
                value8 = 0
                fund_ratio = 0
                if relation != 'GUARANTOR' or types == 'T0':
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCTD_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df1 = df[df['question_no'].isin(
                            ['QYZCFL_GDZCTD_Owner', 'QYZCFL_GDZCTD_PresentPrice', 'QYZCFL_GDZCTD_Ratio'])]
                        data1 = unstack_df(df1, 'question_no', 'answer_content', 'row_num')
                        if data1.shape[0] > 0:
                            com_td_value = data1[(data1['QYZCFL_GDZCTD_PresentPrice'] != '') &
                                                 (data1['QYZCFL_GDZCTD_Owner'] == name)][
                                'QYZCFL_GDZCTD_PresentPrice'].to_list()
                            com_td_prop = data1[(data1['QYZCFL_GDZCTD_Ratio'] != '') &
                                                (data1['QYZCFL_GDZCTD_Owner'] == name)]['QYZCFL_GDZCTD_Ratio'].to_list()
                            for i in range(len(com_td_value)):
                                value1 += float(com_td_value[i]) * float(com_td_prop[i]) * fund_ratio
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCCF_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df2 = df[df['question_no'].isin(
                            ['QYZCFL_GDZCCF_Owner', 'QYZCFL_GDZCCF_PresentPrice', 'QYZCFL_GDZCCF_Ratio'])]
                        data2 = unstack_df(df2, 'question_no', 'answer_content', 'row_num')
                        if data2.shape[0] > 0:
                            com_cf_value = data2[(data2['QYZCFL_GDZCCF_PresentPrice'] != '') &
                                                 (data2['QYZCFL_GDZCCF_Owner'] == name)][
                                'QYZCFL_GDZCCF_PresentPrice'].to_list()
                            com_cf_prop = data2[(data2['QYZCFL_GDZCCF_Ratio'] != '') &
                                                (data2['QYZCFL_GDZCCF_Owner'] == name)]['QYZCFL_GDZCCF_Ratio'].to_list()
                            for i in range(len(com_cf_value)):
                                value2 += float(com_cf_value[i]) * float(com_cf_prop[i]) * fund_ratio
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCFC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df3 = df[df['question_no'].isin(
                            ['QYZCFL_GDZCFC_Owner', 'QYZCFL_GDZCFC_PresentPrice', 'QYZCFL_GDZCFC_Ratio'])]
                        data3 = unstack_df(df3, 'question_no', 'answer_content', 'row_num')
                        if data3.shape[0] > 0:
                            com_fc_value = data3[(data3['QYZCFL_GDZCFC_PresentPrice'] != '') &
                                                 (data3['QYZCFL_GDZCFC_Owner'] == name)][
                                'QYZCFL_GDZCFC_PresentPrice'].to_list()
                            com_fc_prop = data3[(data3['QYZCFL_GDZCFC_Ratio'] != '') &
                                                (data3['QYZCFL_GDZCFC_Owner'] == name)]['QYZCFL_GDZCFC_Ratio'].to_list()
                            for i in range(len(com_fc_value)):
                                value3 += float(com_fc_value[i]) * float(com_fc_prop[i]) * fund_ratio
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCSB_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df4 = df[df['question_no'].isin(['QYZCFL_GDZCSB_Owner', 'QYZCFL_GDZCSB_PresentValue'])]
                        data4 = unstack_df(df4, 'question_no', 'answer_content', 'row_num')
                        if data4.shape[0] > 0:
                            list4 = data4[(data4['QYZCFL_GDZCSB_PresentValue'] != '') &
                                          (data4['QYZCFL_GDZCSB_Owner'] == name)][
                                'QYZCFL_GDZCSB_PresentValue'].to_list()
                            for i in range(len(list4)):
                                value4 += float(list4[i]) * fund_ratio
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCQC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df5 = df[df['question_no'].isin(['QYZCFL_GDZCQC_Owner', 'QYZCFL_GDZCQC_PresentValue'])]
                        data5 = unstack_df(df5, 'question_no', 'answer_content', 'row_num')
                        if data5.shape[0] > 0:
                            list5 = data5[(data5['QYZCFL_GDZCQC_PresentValue'] != '') &
                                          (data5['QYZCFL_GDZCQC_Owner'] == name)][
                                'QYZCFL_GDZCQC_PresentValue'].to_list()
                            for i in range(len(list5)):
                                value5 += float(list5[i]) * fund_ratio
                    if name in df[(df['question_no'] == 'QYZCFL_GDZCQT_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        if relation == 'MAIN' and user_type == 'COMPANY':
                            fund_ratio = 1
                        else:
                            if basic_share_df.shape[0] > 0:
                                fund_ratio1 = basic_share_df[(basic_share_df['basic_share_ent_name'] == name) & (
                                    basic_share_df['basic_share_holder_name'].isin(target_list))][
                                    'basic_share_funded_ratio'].astype(float).sum()
                                fund_ratio = fund_ratio1 if fund_ratio1 > 0 else fundratio
                            else:
                                fund_ratio = fundratio
                        df6 = df[df['question_no'].isin(['QYZCFL_GDZCQT_Owner', 'QYZCFL_GDZCQT_PresentValue'])]
                        data6 = unstack_df(df6, 'question_no', 'answer_content', 'row_num')
                        if data6.shape[0] > 0:
                            list6 = data6[(data6['QYZCFL_GDZCQT_PresentValue'] != '') &
                                          (data6['QYZCFL_GDZCQT_Owner'] == name)][
                                'QYZCFL_GDZCQT_PresentValue'].to_list()
                            for i in range(len(list6)):
                                value6 += float(list6[i]) * fund_ratio
                    if name in df[(df['question_no'] == 'GRZCFL_GDZCFC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        df7 = df[df['question_no'].isin(
                            ['GRZCFL_GDZCFC_Owner', 'GRZCFL_GDZCFC_PresentPrice', 'GRZCFL_GDZCFC_Ratio'])]
                        data7 = unstack_df(df7, 'question_no', 'answer_content', 'row_num')
                        if data7.shape[0] > 0:
                            per_fc_value = data7[(data7['GRZCFL_GDZCFC_PresentPrice'] != '') &
                                                 (data7['GRZCFL_GDZCFC_Owner'] == name)][
                                'GRZCFL_GDZCFC_PresentPrice'].to_list()
                            per_fc_prop = data7[(data7['GRZCFL_GDZCFC_Ratio'] != '') &
                                                (data7['GRZCFL_GDZCFC_Owner'] == name)]['GRZCFL_GDZCFC_Ratio'].to_list()
                            for i in range(len(per_fc_value)):
                                value7 += float(per_fc_value[i]) * float(per_fc_prop[i])
                    if name in df[(df['question_no'] == 'GRZCFL_GDZCQC_Owner') &
                                  (df['answer_content'] != '')]['answer_content'].to_list():
                        df8 = df[df['question_no'].isin(['GRZCFL_GDZCQC_Owner', 'GRZCFL_GDZCQC_PresentValue'])]
                        data8 = unstack_df(df8, 'question_no', 'answer_content', 'row_num')
                        if data8.shape[0] > 0:
                            list8 = data8[(data8['GRZCFL_GDZCQC_PresentValue'] != '') &
                                          (data8['GRZCFL_GDZCQC_Owner'] == name)][
                                'GRZCFL_GDZCQC_PresentValue'].to_list()
                            for i in range(len(list8)):
                                value8 += float(list8[i])
                    asset_fixed_value = value1 + value2 + value3 + value4 + value5 + value6 + value7 + value8
                    house_value += value7
                    asset_fixed += asset_fixed_value
                    real_estate_amt += value1 + value2 + value3 + value7

            # 是否有企业征信
            self.variables['if_ent_credit_report'] = 1 if ent_credit_cnt > 0 else 0
            # 对外投资 = G模块 sum(企业资产  流动资产-对外投资:现值*B模块 实际持股份额+个人资产 流动资产-对外投资:现值)
            asset_investment = get_answer(df, 'GRZCFL_LDZCDWTZ_PresentValue') + \
                               get_answer(df, 'QYZCFL_LDZCDWTZ_PresentValue') * fundratio
            self.variables['external_invest_amt'] = asset_investment

            # 其他流动资产 = G模块 sum(企业资产 流动资产-其他：现值 * B3实际持股份额 + 个人资产 流动资产-股票/基金：现值 + 流动资产-其他：现值)
            asset_other_cash = get_answer(df, 'GRZCFL_LDZCGPJJ_PresentValue') + \
                               get_answer(df, 'GRZCFL_LDZCQT_PresentValue') + \
                               get_answer(df, 'QYZCFL_LDZCQT_PresentValue') * fundratio

            # 总资产 = 所有资产子项相加
            asset_amt = asset_cash + asset_receivable + asset_stock + asset_prepayment + asset_fixed + asset_investment + asset_other_cash
            self.variables['asset_amt'] = asset_amt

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
                temp_df1[['GRFZFL_YHFZJYXDK_StartDate', 'GRFZFL_YHFZJYXDK_DueDate', 'GRFZFL_YHFZJYXDK_JointLoanMark']] = temp_df1[[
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
                temp_df2[['GRFZFL_FYHFZJYXDK_StartDate', 'GRFZFL_FYHFZJYXDK_DueDate', 'GRFZFL_FYHFZJYXDK_JointLoanMark']] = temp_df2[[
                    'GRFZFL_FYHFZJYXDK_StartDate', 'GRFZFL_FYHFZJYXDK_DueDate', 'GRFZFL_FYHFZJYXDK_JointLoanMark']].fillna('')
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
                temp_df3[['GRFZFL_YHFZXFXDK_StartDate', 'GRFZFL_YHFZXFXDK_DueDate', 'GRFZFL_YHFZXFXDK_JointLoanMark']] = temp_df3[[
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
                    'GRFZFL_FYHJGFZXFXDK_LoanAmount', 'GRFZFL_FYHJGFZXFXDK_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df4[['GRFZFL_FYHJGFZXFXDK_StartDate', 'GRFZFL_FYHJGFZXFXDK_DueDate', 'GRFZFL_FYHJGFZXFXDK_JointLoanMark']] = temp_df4[[
                    'GRFZFL_FYHJGFZXFXDK_StartDate', 'GRFZFL_FYHJGFZXFXDK_DueDate', 'GRFZFL_FYHJGFZXFXDK_JointLoanMark']].fillna('')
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
                    'GRFZFL_YHFZXFXDKFC_LoanAmount', 'GRFZFL_YHFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df5[['GRFZFL_YHFZXFXDKFC_StartDate', 'GRFZFL_YHFZXFXDKFC_DueDate', 'GRFZFL_YHFZXFXDKFC_JointLoanMark']] = temp_df5[[
                    'GRFZFL_YHFZXFXDKFC_StartDate', 'GRFZFL_YHFZXFXDKFC_DueDate', 'GRFZFL_YHFZXFXDKFC_JointLoanMark']].fillna('')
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
                    'GRFZFL_FYHJGFZXFXDKFC_LoanAmount', 'GRFZFL_FYHJGFZXFXDKFC_LoanBalance']].replace(np.nan, '0').replace('', '0')
                temp_df6[['GRFZFL_FYHJGFZXFXDKFC_StartDate', 'GRFZFL_FYHJGFZXFXDKFC_DueDate', 'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark']] = temp_df6[[
                    'GRFZFL_FYHJGFZXFXDKFC_StartDate', 'GRFZFL_FYHJGFZXFXDKFC_DueDate', 'GRFZFL_FYHJGFZXFXDKFC_JointLoanMark']].fillna('')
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

            # 企业征信负债
            com_debt_bh = 0
            com_debt_bh_bal_lst = df[df['question_no'] == 'QYFZFL_ZXFZYHBH_LoanBalance']['answer_content'].to_list()
            com_debt_bh_prop_lst = df[df['question_no'] == 'QYFZFL_ZXFZYHBH_MarginRatio']['answer_content'].to_list()
            if len(com_debt_bh_bal_lst) > 0 and len(com_debt_bh_prop_lst) > 0:
                com_debt_bh_bal = ['0' if x is None or x == '' else x for x in com_debt_bh_bal_lst]
                com_debt_bh_prop = ['0' if x is None or x == '' else x for x in com_debt_bh_prop_lst]
                for i in range(len(com_debt_bh_bal)):
                    com_debt_bh += float(com_debt_bh_bal[i]) * (1 - float(com_debt_bh_prop[i]))
            com_debt_hp = 0
            com_debt_hp_bal_lst = df[df['question_no'] == 'QYFZFL_ZXFZYHCDHP_LoanBalance']['answer_content'].to_list()
            com_debt_hp_prop_lst = df[df['question_no'] == 'QYFZFL_ZXFZYHCDHP_MarginRatio']['answer_content'].to_list()
            if len(com_debt_hp_bal_lst) > 0 and len(com_debt_hp_prop_lst) > 0:
                com_debt_hp_bal = ['0' if x is None or x == '' else x for x in com_debt_hp_bal_lst]
                com_debt_hp_prop = ['0' if x is None or x == '' else x for x in com_debt_hp_prop_lst]
                for i in range(len(com_debt_hp_bal)):
                    com_debt_hp += float(com_debt_hp_bal[i]) * (1 - float(com_debt_hp_prop[i]))
            com_debt_xyz = 0
            com_debt_xyz_bal_lst = df[df['question_no'] == 'QYFZFL_ZXFZXYZ_LoanBalance']['answer_content'].to_list()
            com_debt_xyz_prop_lst = df[df['question_no'] == 'QYFZFL_ZXFZXYZ_MarginRatio']['answer_content'].to_list()
            if len(com_debt_xyz_bal_lst) > 0 and len(com_debt_xyz_prop_lst) > 0:
                com_debt_xyz_bal = ['0' if x is None or x == '' else x for x in com_debt_xyz_bal_lst]
                com_debt_xyz_prop = ['0' if x is None or x == '' else x for x in com_debt_xyz_prop_lst]
                for i in range(len(com_debt_xyz_bal)):
                    com_debt_xyz += float(com_debt_xyz_bal[i]) * (1 - float(com_debt_xyz_prop[i]))
            com_debt_qt = 0
            com_debt_qt_bal_lst = df[df['question_no'] == 'QYFZFL_ZXFZQT_LoanBalance']['answer_content'].to_list()
            com_debt_qt_prop_lst = df[df['question_no'] == 'QYFZFL_ZXFZQT_MarginRatio']['answer_content'].to_list()
            if len(com_debt_qt_bal_lst) > 0 and len(com_debt_qt_prop_lst) > 0:
                com_debt_qt_bal = ['0' if x is None or x == '' else x for x in com_debt_qt_bal_lst]
                com_debt_qt_prop = ['0' if x is None or x == '' else x for x in com_debt_qt_prop_lst]
                for i in range(len(com_debt_qt_bal)):
                    com_debt_qt += float(com_debt_qt_bal[i]) * (1 - float(com_debt_qt_prop[i]))
            com_credit_debt = get_answer(df, 'QYFZFL_ZXFZZCQJK_LoanBalance') + \
                              get_answer(df, 'QYFZFL_ZXFZDQJK_LoanBalance') + \
                              get_answer(df, 'QYFZFL_ZXFZXHTZ_LoanBalance') + \
                              com_debt_bh + com_debt_hp + com_debt_xyz + com_debt_qt
            credit_debt = per_credit_debt + com_credit_debt

            # 对外担保负债
            external_guar = get_answer(df, 'GRFZFL_QTFZDWDB_GuaranteeBalance') + \
                            get_answer(df, 'QYFZFL_QTFZDWDB_GuaranteeBalance') * fundratio

            # 应付账款负债
            payable_debt = get_answer(df, 'QYFZFL_JYXFZYFZK_PayAmount') * fundratio

            # 预收账款负债
            prereceive_debt = get_answer(df, 'QYFZFL_JYXFZYSZK_AdvanceBalance') * fundratio

            # 其他负债
            other_debt = get_answer(df, 'GRFZFL_QTFZ_DebtBalance') + \
                         get_answer(df, 'QYFZFL_QTFZ_DebtBalance') * fundratio

            debt_amt = credit_debt + external_guar + payable_debt + prereceive_debt + other_debt
            debt_amt1 = credit_debt + external_guar * 0.5 + payable_debt + prereceive_debt + other_debt
            self.variables['debt_amt'] = debt_amt1
            net_asset_amt = asset_amt - debt_amt1
            # 净资产=总资产-总负债, 复用调查报告 资产负债表”所有者权益“
            self.variables['net_asset'] = net_asset_amt
            # 资产负债率, 复用调查报告 资产负债表”资产负债率“
            self.variables['high_debt_asset_ratio'] = round(debt_amt1 / asset_amt, 6) if asset_amt > 0 else 1
            # 对外担保负债
            self.variables['guarantee_liability_amount'] = external_guar
            sale_amt = 0
            flexible_cost = 0
            if industry == 'X_TRADE':
                # 损益表-营业额
                sale_amt_v1 = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = 0
                sale_typ_amt = df[(df['question_no'] == 'JYXX_MSMC_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_typ_prop = df[(df['question_no'] == 'JYXX_MSMC_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_typ_amt) > 0:
                    for i in range(len(sale_typ_amt)):
                        sale_amt_v2 += float(sale_typ_amt[i]) / float(sale_typ_prop[i]) if float(
                            sale_typ_prop[i]) > 0 else 0
                    sale_amt_v2 = sale_amt_v2 / len(sale_typ_amt)
                sale_amt_v3 = 0
                sale_cus_amt = df[(df['question_no'] == 'JYXX_IDC_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_cus_prop = df[(df['question_no'] == 'JYXX_IDC_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_cus_amt) > 0:
                    for i in range(len(sale_cus_amt)):
                        sale_amt_v3 += float(sale_cus_amt[i]) / float(sale_cus_prop[i]) if float(
                            sale_cus_prop[i]) > 0 else 0
                    sale_amt_v3 = sale_amt_v3 / len(sale_cus_amt)
                sale_amt_v4 = 0
                for i in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'], ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt4 = get_answer(df, i[0])
                    m_list = df[df['question_no'] == i[1]]['answer_content'].tolist()
                    if len(m_list) > 0:
                        prop4 = len(str(m_list[0]).split(','))
                        sale_amt_v4 += amt4 * prop4
                sale_amt_v5 = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
                sale_amt_v6 = get_answer(df, 'JYLR_LastYearValue') / get_answer(df, 'JYLR_NetProfit') if get_answer(df,
                                                                                                                    'JYLR_NetProfit') > 0 else 0
                sale_amt_v7 = get_answer(df, 'JYXX_TaxReturn') / get_answer(df, 'JYXX_OccupyRatio') if get_answer(df,
                                                                                                                  'JYXX_OccupyRatio') > 0 else 0
                sale_amt_v8 = (get_answer(df, 'QYZCFL_JYXLDZCCH_StockValue') /
                               get_answer(df, 'QYZCFL_JYXLDZCCH_TurnoverDays')) * 365 / \
                              (get_answer(df, 'XSEJCBXX_StockCost') / get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')) \
                    if get_answer(
                    df, 'QYZCFL_JYXLDZCCH_TurnoverDays') > 0 and get_answer(
                    df, 'XSEJCBXX_TOneYearSalesVolume') > 0 and get_answer(
                    df, 'XSEJCBXX_StockCost') > 0 else 0
                # sale_amt_v9 = 0
                sale_amt_v9_lst = df[(df['question_no'] == 'JXYX_SALE_CHANNELName') & (df['answer_content'] != '')][
                    'answer_content'].to_list()
                if '其他' in sale_amt_v9_lst or '间接出口' in sale_amt_v9_lst:
                    sale_channel_amt = df[(df['question_no'] == 'JXYX_SALE_YearBusinessVolume') &
                                          (df['answer_content'] != '')]['answer_content'].to_list()
                    sale_channel_prop = df[(df['question_no'] == 'JXYX_SALE_BusinessVolumeProp') &
                                           (df['answer_content'] != '')]['answer_content'].to_list()
                    sale_amt_v9 = 0
                    if len(sale_channel_amt) > 0:
                        for i in range(len(sale_channel_amt)):
                            sale_amt_v9 += float(sale_channel_amt[i]) / float(sale_channel_prop[i]) if float(
                                sale_channel_prop[i]) > 0 else 0
                        sale_amt_v9 = sale_amt_v9 / len(sale_channel_amt)
                else:
                    sale_amt_v9 = get_answer(df, 'JXYX_EXPORT_REBATE') / get_answer(df,
                                                                                    'JXYX_CUSTOME_RATIO') if get_answer(
                        df, 'JXYX_CUSTOME_RATIO') > 0 else 0
                sale_cnt = 0
                sale_amt = 0
                for x in [sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4,
                          sale_amt_v5, sale_amt_v6, sale_amt_v7, sale_amt_v8, sale_amt_v9]:
                    if x > 0:
                        sale_cnt += 1
                        sale_amt += x

                sale_amt_all = sale_amt_v1 + sale_amt_v2 + sale_amt_v3 + sale_amt_v4 + sale_amt_v5 + sale_amt_v6 + sale_amt_v7 + sale_amt_v8 + sale_amt_v9
                max_sale_amt = max(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6,
                                   sale_amt_v7, sale_amt_v8, sale_amt_v9)
                min_sale_amt = min(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6,
                                   sale_amt_v7, sale_amt_v8, sale_amt_v9)
                sale_cnt_cal = sale_cnt
                sale_cnt = 1 if sale_cnt <= 1 else sale_cnt - 1 if sale_cnt <= 8 else sale_cnt - 2
                sale_amt = (sale_amt_all - max_sale_amt - min_sale_amt) if sale_cnt_cal >= 2 else sale_amt_all
                sale_amt /= sale_cnt if sale_cnt > 0 else 1
                # 损益表-营业可变成本
                flexible_cost = get_answer(df, 'XSEJCBXX_StockCost')
            if industry == 'X_SERVICE':
                # 损益表-营业额
                sale_amt_v1 = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = get_answer(df, 'JYXX_NOS_LastYearSale')
                sale_amt_v3 = 0
                for i in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'], ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt3 = get_answer(df, i[0])
                    m_list = df[df['question_no'] == i[1]]['answer_content'].tolist()
                    if len(m_list) > 0:
                        prop3 = len(str(m_list[0]).split(','))
                        sale_amt_v3 += amt3 * prop3
                sale_amt_v4 = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
                sale_amt_v5 = get_answer(df, 'JYXX_TaxReturn') / get_answer(df, 'JYXX_OccupyRatio') \
                    if get_answer(df, 'JYXX_OccupyRatio') > 0 else 0
                sale_amt_v6 = get_answer(df, 'JYLR_LastYearValue') / get_answer(df, 'JYLR_NetProfit') \
                    if get_answer(df, 'JYLR_NetProfit') > 0 else 0
                sale_cnt = 0
                sale_amt = 0
                for x in [sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4,
                          sale_amt_v5, sale_amt_v6]:
                    if x > 0:
                        sale_cnt += 1
                        sale_amt += x
                sale_amt_all = sale_amt_v1 + sale_amt_v2 + sale_amt_v3 + sale_amt_v4 + sale_amt_v5 + sale_amt_v6
                max_sale_amt = max(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6)
                min_sale_amt = min(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6)
                sale_cnt_cal = sale_cnt
                sale_cnt = 1 if sale_cnt <= 1 else sale_cnt - 1 if sale_cnt <= 5 else sale_cnt - 2
                sale_amt = (sale_amt_all - max_sale_amt - min_sale_amt) if sale_cnt_cal >= 2 else sale_amt_all
                sale_amt /= sale_cnt if sale_cnt > 0 else 1
                # 损益表-营业可变成本
                flexible_cost = get_answer(df, 'XSEJCBXX_StockCost') + get_answer(df, 'XSEJCBXX_WagesCost')
            if industry == 'X_MANUFACTURE':
                # 损益表-营业额
                sale_amt_v1 = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = 0
                sale_typ_amt = df[(df['question_no'] == 'JYXX_BT_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_typ_prop = df[(df['question_no'] == 'JYXX_BT_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_typ_amt) > 0:
                    for i in range(len(sale_typ_amt)):
                        sale_amt_v2 += float(sale_typ_amt[i]) / float(sale_typ_prop[i]) if float(
                            sale_typ_prop[i]) > 0 else 0
                    sale_amt_v2 = sale_amt_v2 / len(sale_typ_amt)
                sale_amt_v3 = 0
                sale_cus_amt = df[(df['question_no'] == 'JYXX_LPC_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_cus_prop = df[(df['question_no'] == 'JYXX_LPC_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_cus_amt) > 0:
                    for i in range(len(sale_cus_amt)):
                        sale_amt_v3 += float(sale_cus_amt[i]) / float(sale_cus_prop[i]) if float(
                            sale_cus_prop[i]) > 0 else 0
                    sale_amt_v3 = sale_amt_v3 / len(sale_cus_amt)
                sale_amt_v4 = 0
                for i in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'], ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt4 = get_answer(df, i[0])
                    m_list = df[df['question_no'] == i[1]]['answer_content'].tolist()
                    if len(m_list) > 0:
                        prop4 = len(str(m_list[0]).split(','))
                        sale_amt_v4 += amt4 * prop4
                sale_amt_v5 = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
                sale_amt_v6 = get_answer(df, 'JYXX_TaxReturn') / get_answer(df, 'JYXX_OccupyRatio') \
                    if get_answer(df, 'JYXX_OccupyRatio') > 0 else 0
                sale_amt_v7 = get_answer(df, 'JYLR_LastYearValue') / get_answer(df, 'JYLR_NetProfit') \
                    if get_answer(df, 'JYLR_NetProfit') > 0 else 0
                # sale_amt_v8 = 0
                sale_amt_v8_lst = df[(df['question_no'] == 'JXYX_SALE_CHANNELName') & (df['answer_content'] != '')][
                    'answer_content'].to_list()
                if '其他' in sale_amt_v8_lst or '间接出口' in sale_amt_v8_lst:
                    sale_channel_amt = df[(df['question_no'] == 'JXYX_SALE_YearBusinessVolume') &
                                          (df['answer_content'] != '')]['answer_content'].to_list()
                    sale_channel_prop = df[(df['question_no'] == 'JXYX_SALE_BusinessVolumeProp') &
                                           (df['answer_content'] != '')]['answer_content'].to_list()
                    sale_amt_v8 = 0
                    if len(sale_channel_amt) > 0:
                        for i in range(len(sale_channel_amt)):
                            sale_amt_v8 += float(sale_channel_amt[i]) / float(sale_channel_prop[i]) if float(
                                sale_channel_prop[i]) > 0 else 0
                        sale_amt_v8 = sale_amt_v8 / len(sale_channel_amt)
                else:
                    sale_amt_v8 = get_answer(df, 'JXYX_EXPORT_REBATE') / get_answer(df,
                                                                                    'JXYX_CUSTOME_RATIO') if get_answer(
                        df, 'JXYX_CUSTOME_RATIO') > 0 else 0
                sale_cnt = 0
                sale_amt = 0
                for x in [sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4,
                          sale_amt_v5, sale_amt_v6, sale_amt_v7, sale_amt_v8]:
                    if x > 0:
                        sale_cnt += 1
                        sale_amt += x
                sale_amt_all = sale_amt_v1 + sale_amt_v2 + sale_amt_v3 + sale_amt_v4 + sale_amt_v5 + sale_amt_v6 + sale_amt_v7 + sale_amt_v8
                max_sale_amt = max(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6,
                                   sale_amt_v7, sale_amt_v8)
                min_sale_amt = min(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5, sale_amt_v6,
                                   sale_amt_v7, sale_amt_v8)
                sale_cnt_cal = sale_cnt
                sale_cnt = 1 if sale_cnt <= 1 else sale_cnt - 1 if sale_cnt <= 7 else sale_cnt - 2
                sale_amt = (sale_amt_all - max_sale_amt - min_sale_amt) if sale_cnt_cal >= 2 else sale_amt_all
                sale_amt /= sale_cnt if sale_cnt > 0 else 1
                # 损益表-营业可变成本
                flexible_cost = get_answer(df, 'XSEJCBXX_StockCost')
            if industry == 'X_INDUSTRY':
                # 损益表-营业额
                sale_amt_v1 = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = get_answer(df, 'JYXX_BAP_LastYearFinishQuantity')
                sale_amt_v3 = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome') - get_answer(df,
                                                                                             'XSEJCBXX_RunningWaterAmount')
                sale_amt_v4 = get_answer(df, 'JYLR_LastYearValue') / get_answer(df, 'JYLR_NetProfit') \
                    if get_answer(df, 'JYLR_NetProfit') > 0 else 0
                sale_amt_v5 = get_answer(df, 'JYXX_TaxReturn') / get_answer(df, 'JYXX_OccupyRatio') \
                    if get_answer(df, 'JYXX_OccupyRatio') > 0 else 0
                sale_cnt = 0
                sale_amt = 0
                for x in [sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4,
                          sale_amt_v5]:
                    if x > 0:
                        sale_cnt += 1
                        sale_amt += x
                sale_amt_all = sale_amt_v1 + sale_amt_v2 + sale_amt_v3 + sale_amt_v4 + sale_amt_v5
                max_sale_amt = max(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5)
                min_sale_amt = min(sale_amt_v1, sale_amt_v2, sale_amt_v3, sale_amt_v4, sale_amt_v5)
                sale_cnt_cal = sale_cnt
                sale_cnt = 1 if sale_cnt <= 1 else sale_cnt - 1 if sale_cnt <= 4 else sale_cnt - 2
                sale_amt = (sale_amt_all - max_sale_amt - min_sale_amt) if sale_cnt_cal >= 2 else sale_amt_all
                sale_amt /= sale_cnt if sale_cnt > 0 else 1
                # 损益表-营业可变成本
                flexible_cost = get_answer(df, 'XSEJCBXX_StockCost') + get_answer(df, 'XSEJCBXX_WagesCost')
            if industry == 'X_UNIVERSAL':
                # 损益表-营业额
                sale_amt_v1 = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
                sale_amt_v3 = get_answer(df, 'JYLR_LastYearValue') / get_answer(df, 'JYLR_NetProfit') \
                    if get_answer(df, 'JYLR_NetProfit') > 0 else 0
                sale_cnt = 0
                sale_amt = 0
                for x in [sale_amt_v1, sale_amt_v2, sale_amt_v3]:
                    if x > 0:
                        sale_cnt += 1
                        sale_amt += x
                sale_amt /= sale_cnt if sale_cnt > 0 else 1
                # 损益表-营业可变成本
                flexible_cost = get_answer(df, 'XSEJCBXX_StockCost')
            self.variables['sale_amt'] = sale_amt
            # 损益表-毛利润
            gross_profit = sale_amt - flexible_cost
            # 损益表-毛利润率
            gross_profit_ratio = gross_profit / sale_amt if sale_amt > 0 else 0
            # 损益表-营业固定成本
            fixed_cost = get_answer(df, 'XSEJCBXX_TotalExpenditureAmount') - \
                         flexible_cost - \
                         get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost')
            # 损益表-其他支出
            other_cost = get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost')
            # 损益表-其他收入
            other_income = get_answer(df, 'GRZCFL_LDZCDWTZ_YearCheckShareAmount') + \
                           get_answer(df, 'QYZCFL_LDZCDWTZ_YearCheckShareAmount') + \
                           get_answer(df, 'JKR_GLXZ_SpouseCheckYearIncome')
            # 损益表-净利润
            net_profit_value = gross_profit - fixed_cost - other_cost + other_income
            self.variables['net_profit_value'] = net_profit_value
            # 损益表-净利润率
            net_profit_ratio = net_profit_value / sale_amt if sale_amt > 0 else 0
            # 销贷比
            credit_debt_clean = per_credit_debt - get_answer(df, 'GRFZFL_YHFZXFXDKFC_LoanBalance') + other_debt
            sale_amt_clean = sale_amt * fundratio
            # sale_loan_ratio = credit_debt_clean / sale_amt_clean
            self.variables['financial_institution_loan_total'] = credit_debt_clean
            self.variables['sale_amt_clean'] = sale_amt_clean
            self.variables['house_value'] = house_value

            # 是否信用贷款
            full_msg = self.full_msg['strategyParam']
            if_credit = 1 if full_msg.get('guaranteeTypes') is None or full_msg.get('guaranteeTypes') == '005' else 0
            self.variables['if_credit'] = if_credit

            # 信用贷款 借款人年龄
            now = datetime.datetime.now()
            if self.base_type == "U_PERSONAL":
                age = now.year - int(self.id_card_no[6:10])
                if pd.to_datetime(self.id_card_no[6:14]) + offsets.DateOffset(months=age * 12) < now:
                    age -= 1
                self.variables['credit_main_age'] = age

            # 信用贷款 资产负债率
            self.variables['credit_debt_asset_ratio'] = round(debt_amt1 / asset_amt, 6) if asset_amt > 0 else 1

            # 信用贷款 房产净值
            credit_house_net_value = get_answer(df, 'GRZCFL_GDZCFC_NetValue') + \
                                     get_answer(df, 'QYZCFL_GDZCFC_NetValue')
            self.variables['credit_house_net_value'] = credit_house_net_value

            # 信用贷款 存贷比
            deposit_amt_6m = get_answer(df, 'GRZCFL_LDZCHBZJ_HalfYearDayAvg') + \
                             get_answer(df, 'QYZCFL_JYXLDZCHBZJ_HalfYearDayAvg')
            self.variables['deposit_amt_6m'] = deposit_amt_6m

            # 调查报告
            self.variables['profitloss_sale_amt'] = sale_amt
            self.variables['profitloss_flexible_cost'] = flexible_cost
            self.variables['profitloss_gross_profit_amt'] = gross_profit
            self.variables['profitloss_gross_profit_ratio'] = gross_profit_ratio
            self.variables['profitloss_fixed_cost'] = fixed_cost
            self.variables['profitloss_other_cost'] = other_cost
            self.variables['profitloss_other_income'] = other_income
            self.variables['profitloss_net_profit_amt'] = net_profit_value
            self.variables['profitloss_net_profit_ratio'] = net_profit_ratio

            self.variables['debtasset_cash_asset'] = asset_cash
            self.variables['debtasset_receivable_asset'] = asset_receivable
            self.variables['debtasset_stock_asset'] = asset_stock
            self.variables['debtasset_prepayment_asset'] = asset_prepayment
            self.variables['debtasset_fixed_asset'] = asset_fixed
            self.variables['debtasset_investment_asset'] = asset_investment
            self.variables['debtasset_other_cash_asset'] = asset_other_cash
            self.variables['debtasset_total_asset'] = asset_amt
            self.variables['debtasset_debt_asset_ratio'] = round(debt_amt1 / asset_amt, 6) if asset_amt > 0 else 1
            self.variables['debtasset_credit_debt'] = credit_debt
            self.variables['debtasset_external_guar_debt'] = external_guar
            self.variables['debtasset_payable_debt'] = payable_debt
            self.variables['debtasset_prereceive_debt'] = prereceive_debt
            self.variables['debtasset_other_debt'] = other_debt
            self.variables['debtasset_total_debt'] = debt_amt1
            self.variables['debtasset_net_asset'] = net_asset_amt
            sale_loan = credit_debt - \
                        get_answer(df, 'GRFZFL_YHFZXFXDKFC_LoanBalance') - \
                        get_answer(df, 'GRFZFL_FYHJGFZXFXDKFC_LoanBalance') + \
                        other_debt
            self.variables['debtasset_deposit_loan_ratio'] = sale_loan / (
                    sale_amt * fundratio) if sale_amt * fundratio > 0 else 0

    def _capital_requirement_stat(self, df, dic_df):
        flowincome_T1_sale_amt = self.variables['profitloss_sale_amt']
        flowincome_T1_net_profit_ratio = self.variables['profitloss_net_profit_ratio']
        flowincome_T0_sale_amt = get_answer(df, 'XSEJCBXX_ExpectTYearSalesVolume')
        flowincome_own_income = self.variables['debtasset_cash_asset']
        flowincome_now_flowable = 0  # 现有流动资金贷款 个人经营性贷款+企业贷款（中长期、短期、循环透支）
        query_data = self.full_msg['strategyParam']['queryData']
        name_list = []
        for data in query_data:
            name = data.get("name")
            user_type = data.get("userType")
            relation = data.get("relation")
            survey_type = data.get("surveyType")
            if relation == 'GUARANTOR' and survey_type in ('T1', 'T2', 'T3', 'T4', 'T5'):
                continue
            else:
                name_list.append(name)
        if if_question_exist(df, 'QYFZFL_ZXFZZCQJK_Borrower'):
            temp_1_df = unstack_df(
                df[df['question_no'].isin(['QYFZFL_ZXFZZCQJK_Borrower', 'QYFZFL_ZXFZZCQJK_LoanAmount'])],
                'question_no', 'answer_content', 'row_num')
            temp_1_df['QYFZFL_ZXFZZCQJK_LoanAmount'] = temp_1_df['QYFZFL_ZXFZZCQJK_LoanAmount'].astype(float)
            flowincome_now_flowable += temp_1_df[temp_1_df['QYFZFL_ZXFZZCQJK_Borrower'].isin(name_list)][
                'QYFZFL_ZXFZZCQJK_LoanAmount'].sum()
        if if_question_exist(df, 'QYFZFL_ZXFZDQJK_Borrower'):
            temp_2_df = unstack_df(
                df[df['question_no'].isin(['QYFZFL_ZXFZDQJK_Borrower', 'QYFZFL_ZXFZDQJK_LoanAmount'])],
                'question_no', 'answer_content', 'row_num')
            temp_2_df['QYFZFL_ZXFZDQJK_LoanAmount'] = temp_2_df['QYFZFL_ZXFZDQJK_LoanAmount'].astype(float)
            flowincome_now_flowable += temp_2_df[temp_2_df['QYFZFL_ZXFZDQJK_Borrower'].isin(name_list)][
                'QYFZFL_ZXFZDQJK_LoanAmount'].sum()
        if if_question_exist(df, 'QYFZFL_ZXFZXHTZ_Borrower'):
            temp_3_df = unstack_df(
                df[df['question_no'].isin(['QYFZFL_ZXFZXHTZ_Borrower', 'QYFZFL_ZXFZXHTZ_LoanAmount'])],
                'question_no', 'answer_content', 'row_num')
            temp_3_df['QYFZFL_ZXFZXHTZ_LoanAmount'] = temp_3_df['QYFZFL_ZXFZXHTZ_LoanAmount'].astype(float)
            flowincome_now_flowable += temp_3_df[temp_3_df['QYFZFL_ZXFZXHTZ_Borrower'].isin(name_list)][
                'QYFZFL_ZXFZXHTZ_LoanAmount'].sum()
        if if_question_exist(df, 'GRFZFL_YHFZJYXDK_Borrower'):
            temp_4_df = unstack_df(
                df[df['question_no'].isin(['GRFZFL_YHFZJYXDK_Borrower', 'GRFZFL_YHFZJYXDK_LoanAmount'])],
                'question_no', 'answer_content', 'row_num')
            temp_4_df['GRFZFL_YHFZJYXDK_LoanAmount'] = temp_4_df['GRFZFL_YHFZJYXDK_LoanAmount'].astype(float)
            flowincome_now_flowable += temp_4_df[temp_4_df['GRFZFL_YHFZJYXDK_Borrower'].isin(name_list)][
                'GRFZFL_YHFZJYXDK_LoanAmount'].sum()
        if if_question_exist(df, 'GRFZFL_FYHFZJYXDK_Borrower'):
            temp_5_df = unstack_df(
                df[df['question_no'].isin(['GRFZFL_FYHFZJYXDK_Borrower', 'GRFZFL_FYHFZJYXDK_LoanAmount'])],
                'question_no', 'answer_content', 'row_num')
            temp_5_df['GRFZFL_FYHFZJYXDK_LoanAmount'] = temp_5_df['GRFZFL_FYHFZJYXDK_LoanAmount'].astype(float)
            flowincome_now_flowable += temp_5_df[temp_5_df['GRFZFL_FYHFZJYXDK_Borrower'].isin(name_list)][
                'GRFZFL_FYHFZJYXDK_LoanAmount'].sum()

        flowincome_receivable = get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue')
        flowincome_prepayment = get_answer(df, 'QYZCFL_JYXLDZCYFZK_PresentValue')
        flowincome_stock = get_answer(df, 'QYZCFL_JYXLDZCCH_PresentValue')
        flowincome_payable = get_answer(df, 'QYFZFL_JYXFZYFZK_PayAmount')
        flowincome_prereceive = get_answer(df, 'QYFZFL_JYXFZYSZK_AdvanceBalance')
        temp_var = flowincome_receivable + flowincome_prepayment + flowincome_stock - flowincome_payable - flowincome_prereceive
        if flowincome_T1_sale_amt > 0 and temp_var > 0:
            flowincome_extra_flowable_limit = flowincome_T0_sale_amt * (1 - flowincome_T1_net_profit_ratio) / (
                    360 * temp_var / flowincome_T1_sale_amt) - flowincome_own_income - flowincome_now_flowable
            self.variables['flowincome_extra_flowable_limit'] = max(flowincome_extra_flowable_limit, 0)
        self.variables['flowincome_T1_sale_amt'] = flowincome_T1_sale_amt
        self.variables['flowincome_T1_net_profit_ratio'] = flowincome_T1_net_profit_ratio
        self.variables['flowincome_T0_sale_amt'] = flowincome_T0_sale_amt
        self.variables['flowincome_own_income'] = flowincome_own_income
        self.variables['flowincome_now_flowable'] = flowincome_now_flowable
        self.variables['flowincome_receivable'] = flowincome_receivable
        self.variables['flowincome_prepayment'] = flowincome_prepayment
        self.variables['flowincome_stock'] = flowincome_stock
        self.variables['flowincome_payable'] = flowincome_payable
        self.variables['flowincome_prereceive'] = flowincome_prereceive

    def transform(self):
        self._survey_info()
        # self._check_has_lite_income()
        # self._basic_df()
        # self._dic_df()
        df = self._basic_df()
        dic_df = self._dic_df()
        # self._subject_choice(df, dic_df)
        if self.user_type == 'COMPANY':
            self._capital_requirement_stat(df, dic_df)
