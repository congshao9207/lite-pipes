import ast
import json
import re
from datetime import datetime
import jsonpath
import pandas as pd

from . import t00001
from mapping.tranformer import Transformer, unstack_df, if_question_exist
from util.mysql_reader import sql_to_df


def get_answer(df, question_no):
    temp_df = df[(df['question_no'] == question_no) & (df['answer_content'] != '')]
    res = -9999.0
    if temp_df.shape[0] > 0:
        res = temp_df['answer_content'].apply(
            lambda x: float(x) if pd.notna(x) and re.search(r'\d+\.?\d*', x) else 0).sum()
    return res


def get_loan_balance(df, key1, key2):
    temp_df = df[(df['question_no'] == key1) & (df['answer_content'] != '车贷') & (df['answer_content'] != '房贷')]
    res = -9999.0
    if temp_df.shape[0] > 0:
        row_num_list = temp_df['row_num'].tolist()
        temp_df1 = df[(df['question_no'] == key2) & (df['row_num'].isin(row_num_list))]
        if temp_df1.shape[0] > 0:
            res = temp_df1['answer_content'].apply(
                lambda x: float(x) if pd.notna(x) and re.search(r'\d+\.?\d*', x) else 0).sum()

    return res


class T00004(Transformer):
    '''
    交叉验证
    '''
    def __init__(self):
        super().__init__()
        self.df = None
        self.dic_df = None
        self.lite_df = None
        self.variables = {
            # 工程行业指标初始化
            'result_014_gc': -9999,
            'result_015_gc': -9999,
            'result_016_gc': -9999,
            'receivable_amt_gc': -9999,
            'check_fundratio_gc': -9999,
            'survey_fundratio_gc': -9999,
            'result_001_gc':-9999,
            'income_statement_12m_gc': -9999,
            'profitloss_sale_amt_gc': -9999,
            'max_sale_amt_gc': -9999,
            'profitloss_net_profit_value_gc': -9999,
            'net_profit_value_T1_gc': -9999,
            'result_010_gc': -9999,
            'profitloss_net_profit_ratio_gc': -9999,
            'survey_net_profit_ratio_gc': -9999,
            'cal_T0_net_profit_ratio_gc': -9999,
            'cal_receivable_each_amt_gc': -9999,
            'survey_receivable_each_amt_gc': -9999,
            'cal_T1_cost_ratio_gc': -9999,
            'cal_profit2cost_ratio_gc': -9999,
            'result_003_gc': -9999,
            'result_004_gc': -9999,
            'result_005_gc': -9999,
            'receivable_amt_12m_gc': -9999,
            'result_006_gc': -9999,
            'a1_sale_amt_gc':-9999,
            'a2_sale_amt_gc': -9999,
            'a3_sale_amt_gc': -9999,
            'a4_sale_amt_gc': -9999,
            'a5_sale_amt_gc': -9999,
            'result_007_gc':-9999,
            'result_009_gc': -9999,
            'result_011_gc': -9999,
            'result_013_gc':-9999,
            'a1ncal_receivable_each_amt_gc': -9999,
            'a2nsurvey_receivable_each_amt_gc': -9999,
            'cresult_014_gc': -9999,
            'cresult_015_gc': -9999,
            'a1cal_profit2cost_ratio_gc': -9999,
            'a2cal_T1_cost_ratio_gc': -9999,
            'bprofitloss_sale_amt_gc': -9999,
            'cresult_016_gc': -9999,
            'result_005_1_gc': -9999, 'result_005_2_gc': -9999,
            'income_rate_gc': -9999.0, 'business_amt_max_gc': -9999.0, 'business_amt_min_gc': -9999.0,
            'business_diff_rate_gc': -9999.0, 'account_statement_sum_gc': -9999.0, 'last_year_value_gc': -9999.0,
            'account_statement_diff_gc': -9999.0, 'indu_type_total_gc': -9999.0,
            'indu_total_last_year_diff_gc': -9999.0, 'last_year_profit_rate_gc': -9999.0,
            'overall_profit_rate_gc': -9999.0, 'gap_last_year_overall_profit_gc': -9999.0,
            'prior_year_profit_rate_gc': -9999.0, 'gap_prior_year_overall_profit_gc': -9999.0,
            'last_year_pred_net_profit_gc': -9999.0, 'last_year_net_profit_gc': -9999.0,
            'diff_last_year_net_profit_gc': -9999.0, 'prior_year_pred_net_profit_gc': -9999.0,
            'prior_year_net_profit_gc': -9999.0, 'diff_prior_year_net_profit_gc': -9999.0, 'total_receive_gc': -9999.0,
            'sum_receive_gc': -9999.0, 'max_receive_1_gc': -9999.0, 'max_receive_2_gc': -9999.0,
            'max_diff_receive_gc': -9999.0, 'profit_margin_gc': -9999.0, 'gross_profit_margin_gc': -9999.0,
            'accounts_payable_sum_gc': -9999.0, 'accounts_payable_total_gc': -9999.0,
            # 服务行业指标初始化
            'a1check_fundratio_fw': -9999,
            'a2survey_fundratio_fw': -9999,
            'cresult_001_fw': -9999,
            'a2profitloss_sale_amt_fw': -9999,
            'cresult_003_fw': -9999,
            'a1income_statement_12m_fw': -9999,
            'result_007_fw': -9999,
            '1st_receivable_amt_fw': -9999,
            '2nd_receivable_amt_fw': -9999,
            'result_014_fw': -9999,
            'survey_seller_list_fw': -9999,
            'top10_seller_list_fw': -9999,
            'survey_buyer_list_fw': -9999,
            'top10_buyer_list_fw': -9999,
            'result_019_fw': -9999,
            'cal_T1_sale_amt_rec_min_fw': -9999,
            'cal_T1_sale_amt_rec_max_fw': -9999,
            'income_receivable_amt_fw': -9999,
            'result_018_fw': -9999,
            'check_fundratio_fw': -9999,
            'survey_fundratio_fw': -9999,
            'result_001_fw': -9999,
            'income_statement_12m_fw': -9999,
            'profitloss_sale_amt_fw': -9999,
            'result_003_fw': -9999,
            'receivable_amt_fw': -9999,
            'result_004_fw': -9999,
            'survey_bal_point_fw': -9999,
            'survey_T1_cost_amt_fw': -9999,
            'result_005_fw': -9999,
            'max_sale_amt_fw': -9999,
            'a1_sale_amt_fw': -9999,
            'a2_sale_amt_fw': -9999,
            'a3_sale_amt_fw': -9999,
            'a4_sale_amt_fw': -9999,
            'a5_sale_amt_fw': -9999,
            'a6_sale_amt_fw': -9999,
            'result_006_fw': -9999,
            'profitloss_net_profit_value_fw': -9999,
            'net_profit_value_T1_fw': -9999,
            'result_008_fw': -9999,
            'profitloss_net_profit_ratio_fw': -9999,
            'result_009_fw': -9999,
            'survey_net_profit_ratio_fw': -9999,
            'result_010_fw': -9999,
            'cal_T0_net_profit_ratio_fw': -9999,
            'result_012_fw': -9999,
            'cal_profit2cost_ratio_fw': -9999,
            'cal_T1_cost_ratio_fw': -9999,
            'result_013_fw': -9999,
            'first_receivable_amt_fw': -9999,
            'second_receivable_amt_fw': -9999,
            'result_014_1_fw': -9999,
            'result_014_2_fw': -9999,
            'receivable_amt_12m_fw': -9999,
            'result_015_fw': -9999,

            'income_rate_my': -9999.0,
            'income_rate_g_my': -9999.0, 'income_max_sum_my': -9999.0, 'income_last_year_my': -9999.0,
            'income_rate_max_my': -9999.0,
            'income_rate_min_my': -9999.0, 'income_diff_rate_my': -9999.0, 'business_amt_max_my': -9999.0,
            'business_amt_min_my': -9999.0, 'business_diff_rate_my': -9999.0, 'business_amt_max_g_my': -9999.0,
            'business_amt_min_g_my': -9999.0, 'business_diff_rate_g_my': -9999.0, 'last_year_profit_rate_my': -9999.0,
            'overall_profit_rate_my': -9999.0, 'gap_last_year_overall_profit_my': -9999.0,
            'prior_year_profit_rate_my': -9999.0, 'gap_prior_year_overall_profit_my': -9999.0,
            'last_year_pred_net_profit_my': -9999.0, 'last_year_net_profit_my': -9999.0,
            'diff_last_year_net_profit_my': -9999.0, 'prior_year_pred_net_profit_my': -9999.0,
            'prior_year_net_profit_my': -9999.0, 'diff_prior_year_net_profit_my': -9999.0,
            'profit_sub_cost_my': -9999.0, 'diff_profit_cost_my': -9999.0, 'account_statement_sum_my': -9999.0,
            'last_year_value_my': -9999.0, 'account_statement_diff_my': -9999.0, 'profit_margin_my': -9999.0,
            'gross_profit_margin_my': -9999.0, 'accounts_receivable_sum_my': -9999.0,
            'accounts_receivable_total_my': -9999.0, 'accounts_payable_sum_my': -9999.0,
            'accounts_payable_total_my': -9999.0,
            'income_rate_mode_per_sc': -9999.0,
            'income_rate_product_per_sc': -9999.0, 'income_rate_customer_per_sc': -9999.0,
            'income_rate_sum_sc': -9999.0, 'income_rate_last_year_sc': -9999.0, 'income_rate_max_sc': -9999.0,
            'income_rate_min_sc': -9999.0, 'income_diff_rate_sc': -9999.0, 'income_rate_max_mode_div_sc': -9999.0,
            'income_rate_min_mode_div_sc': -9999.0, 'income_rate_mode_div_diff_sc': -9999.0,
            'income_rate_max_product_div_sc': -9999.0, 'income_rate_min_product_div_sc': -9999.0,
            'income_rate_product_div_diff_sc': -9999.0, 'income_rate_max_customer_div_sc': -9999.0,
            'income_rate_min_customer_div_sc': -9999.0, 'income_rate_customer_div_diff_sc': -9999.0,
            'account_statement_sum_sc': -9999.0, 'account_statement_diff_sc': -9999.0,
            'net_profit_per_last_year_sc': -9999.0, 'net_profit_per_calculate_last_year_sc': -9999.0,
            'net_profit_per_diff_sc': -9999.0, 'net_profit_per_calculate_yb_last_year_sc': -9999.0,
            'net_profit_per_diff_yb_sc': -9999.0, 'net_profit_without_all_cost_sc': -9999.0,
            'net_profit_last_year_sc': -9999.0, 'net_profit_last_year_diff_sc': -9999.0,
            'net_profit_yb_last_year_sc': -9999.0, 'net_profit_last_year_calculate_sc': -9999.0,
            'net_profit_last_year_diff_1_sc': -9999.0, 'net_profit_yb_last_year_calculate_sc': -9999.0,
            'net_profit_yb_last_year_diff_sc': -9999.0, 'gross_profit_without_raw_material_sc': -9999.0,
            'gross_profit_last_year_sc': -9999.0, 'gross_profit_diff_sc': -9999.0,
            'gross_profit_yb_without_raw_material_sc': -9999.0, 'gross_profit_yb_last_year_sc': -9999.0,
            'gross_profit_diff_1_sc': -9999.0, 'gross_profit_per_last_year_sc': -9999.0, 'all_cost_monthly_sc': -9999.0,
            'cost_monthly_in_total_sc': -9999.0, 'all_cost_monthly_diff_sc': -9999.0,
            'debt_receivable_total_sc': -9999.0, 'debt_receivable_detail_sc': -9999.0,
            'requipment_detail_price_sc': -9999.0, 'requipment_total_price_sc': -9999.0,
            'debt_payable_total_sc': -9999.0, 'debt_payable_detail_sc': -9999.0,
            # 'rule1_result': -9999.0, 'rule2_result': -9999.0,
            'account_statement_income': -9999.0, 'sale_amt': -9999.0, 'rule4_result': -9999.0,
            'sum_rec_income': -9999.0, 'rule5_result': -9999.0,
            'T1_sale_amt': -9999.0, 'rule6_result1': -9999.0, 'rule6_result2': -9999.0, 'stock_sale_amt': -9999.0,
            'rule6_result3': -9999.0, 'sale_amt_cal_net_profit': -9999.0, 'rule7_result': -9999.0,
            'expenditure_cal_cost_ratio': -9999.0, 'net_profit_cal_cost_ratio': -9999.0, 'rule8_result': -9999.0,
            'credit_file_not_fund_main': 0,
            'credit_file_not_fund_guar': 0,
            'credit_file_not_fund_guar_name': "",
            'trans_file_not_fund': 0,

            #贸易初始化
            'check_fundratio_my': -9999.0,
            'survey_fundratio_my': -9999.0,
            'result_001_my': -9999.0,
            'profitloss_sale_amt_my': -9999.0,
            'profitloss_net_profit_value_my': -9999.0,
            'profitloss_net_profit_ratio_my': -9999.0,
            'income_statement_12m_my': -9999.0,
            'result_003_my': -9999.0,
            'income_receivable_amt_my': -9999.0,
            'receivable_amt_my': -9999.0,
            'result_004_my': -9999.0,
            'max_sale_amt_my': -9999.0,
            'result_005_my': -9999.0,
            'cal_T1_sale_amt_type_max_my': -9999.0,
            'cal_T1_sale_amt_type_min_my': -9999.0,
            'result_006_my': -9999.0,
            'cal_T1_sale_amt_cus_max_my': -9999.0,
            'cal_T1_sale_amt_cus_min_my': -9999.0,
            'result_007_my': -9999.0,
            'net_profit_value_T1_my': -9999.0,
            'result_009_my': -9999.0,
            'result_010_my': -9999.0,
            'survey_net_profit_ratio_my': -9999.0,
            'result_011_my': -9999.0,
            'cal_T0_net_profit_ratio_my': -9999.0,
            'result_013_my': -9999.0,
            'cal_profit2cost_ratio_my': -9999.0,
            'cal_T1_cost_ratio_my': -9999.0,
            'result_014_my': -9999.0,
            'first_receivable_amt_my': -9999.0,
            'second_receivable_amt_my': -9999.0,
            'result_015_1_my': -9999.0,
            'result_015_2_my': -9999.0,
            'receivable_amt_12m_my': -9999.0,
            'result_016_my': -9999.0,
            'result_019_my': -9999.0,
            'cal_export_amt_my': -9999.0,
            'survey_export_amt_my': -9999.0,
            'result_020_my': -9999.0,


            #制造初始化
            'check_fundratio_zz': -9999.0,
            'survey_fundratio_zz': -9999.0,
            'result_001_zz': -9999.0,
            'profitloss_sale_amt_zz': -9999.0,
            'profitloss_net_profit_value_zz': -9999.0,
            'profitloss_net_profit_ratio_zz': -9999.0,
            'elec_fee_unit_T1_zz': -9999.0,
            'elec_fee_unit_T0_zz': -9999.0,
            'result_002_zz': -9999.0,
            'survey_bal_point_zz': -9999.0,
            'survey_T1_cost_amt_zz': -9999.0,
            'result_003_zz': -9999.0,
            'income_statement_12m_zz': -9999.0,
            'result_005_zz': -9999.0,
            'income_receivable_amt_zz': -9999.0,
            'result_006_zz': -9999.0,
            'max_sale_amt_zz': -9999.0,
            'result_007_zz': -9999.0,
            'cal_T1_sale_amt_type_max_zz': -9999.0,
            'cal_T1_sale_amt_type_min_zz': -9999.0,
            'result_008_zz': -9999.0,
            'cal_t1_sale_amt_cus_max_zz': -9999.0,
            'cal_t1_sale_amt_cus_min_zz': -9999.0,
            'result_009_zz': -9999.0,
            'net_profit_value_T1_zz': -9999.0,
            'result_012_zz': -9999.0,
            'result_013_zz': -9999.0,
            'survey_net_profit_ratio_zz': -9999.0,
            'result_014_zz': -9999.0,
            'cal_T0_net_profit_ratio_zz': -9999.0,
            'result_016_zz': -9999.0,
            'cal_profit2cost_ratio_zz': -9999.0,
            'cal_T1_cost_ratio_zz': -9999.0,
            'result_017_zz': -9999.0,
            'first_receivable_amt_zz': -9999.0,
            'second_receivable_amt_zz': -9999.0,
            'result_015_1_zz': -9999.0,
            'result_015_2_zz': -9999.0,
            'receivable_amt_12m_zz': -9999.0,
            'result_019_zz': -9999.0,
            'raw_cost_T1_amt_zz': -9999.0,
            'survey_raw_cost_amt_zz': -9999.0,
            'result_020_zz': -9999.0,
            'result_021_zz': -9999.0,
            'result_022_zz': -9999.0,
            'cal_export_amt_zz': -9999.0,
            'survey_export_amt_zz': -9999.0,
            'result_023_zz': -9999.0,


            #小通用
            'check_fundratio_xty': -9999.0,
            'survey_fundratio_xty': -9999.0,
            'result_001_xty': -9999.0,
            'profitloss_sale_amt_xty': -9999.0,
            'profitloss_net_profit_value_xty': -9999.0,
            'profitloss_net_profit_ratio_xty': -9999.0,
            'income_statement_12m_xty': -9999.0,
            'result_003_xty': -9999.0,
            'max_sale_amt_xty': -9999.0,
            'result_005_xty': -9999.0,
            'net_profit_value_T1_xty': -9999.0,
            'result_008_xty': -9999.0,
            'result_009_xty': -9999.0,
            'survey_net_profit_ratio_xty': -9999.0,
            'result_010_xty': -9999.0,
            'cal_T0_net_profit_ratio_xty': -9999.0,
            'result_012_xty': -9999.0,
            'cal_profit2cost_ratio_xty': -9999.0,
            'cal_T1_cost_ratio_xty': -9999.0,
            'result_013_xty': -9999.0

        }

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _dic_df(self):
        sql = """select * from iqp_survey_subject where survey_no = %(survey_no)s"""
        dic_df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return dic_df

    def _lite_counterparty(self):
        sql = """select id,
        out_data
        from risk_report_record 
        where out_apply_no = %(app_no)s and report_main_cus_no = %(cus_no)s and product_code = '08001' 
        and out_data is not NULL order by id desc limit 1
        """
        lite_df = sql_to_df(sql, params={'app_no': self.full_msg['strategyParam']['operaNo'], 'cus_no': self.origin_data['cusNo']})
        if len(lite_df)>0:
            income = jsonpath.jsonpath(json.loads(lite_df['out_data'].to_list()[0]), "$..lite_counterparty.lite_income")[0]
            expense = jsonpath.jsonpath(json.loads(lite_df['out_data'].to_list()[0]), "$..lite_counterparty.lite_expense")[0]
            lite_df = pd.concat([pd.DataFrame({'income':income}), pd.DataFrame({'expense':expense})], axis=1)
            lite_df = lite_df.fillna('')
        else:
            lite_df=pd.DataFrame({'id':[],'income':[],'expense':[]})
        return lite_df

    def choice_industry(self):
        # X_TRADE
        # 贸易行业
        # X_SERVICE
        # 服务行业
        # X_MANUFACTURE
        # 制造行业
        # X_INDUSTRY
        # 工程行业
        # X_UNIVERSAL 小通用
        t = t00001.T00001()
        all_variables = t.run(user_name=self.user_name,
                              id_card_no=self.id_card_no,
                              phone=self.phone,
                              user_type=self.user_type,
                              base_type=self.base_type,
                              origin_data=self.origin_data,
                              cached_data=self.cached_data,
                              full_msg=self.full_msg)
        dic_df = self.dic_df.copy()
        if len(dic_df) > 0:
            self.variables['template_no'] = dic_df['template_no'][0]
        if 'X_TRADE' in dic_df['template_no'].to_list():
            self.cross_my()
        elif 'X_INDUSTRY' in dic_df['template_no'].to_list():
            self.cross_gc(all_variables)
        elif 'X_SERVICE' in dic_df['template_no'].to_list():
            self.cross_fw(all_variables)
        elif 'X_MANUFACTURE' in dic_df['template_no'].to_list():
            self.cross_sc()
        elif 'X_UNIVERSAL' in dic_df['template_no'].to_list():
            self.cross_xty()

    # 工程交叉检验变量加工
    def cross_gc(self, all_variables):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            if self.user_type != 'COMPANY':
                self._stock_ratio_rule1(df)
            self._gc_rule2(df, all_variables)
            self._gc_rule3(df, all_variables)
            self._receivable_concentration_rule12(df)
            self._receivable_age_rule13(df)
            self._gc_rule6(df, all_variables)
            self._net_profit_value_rule7(df, all_variables)
            # self._gc_rule8(df)
            self._net_profit_ratio_rule8(df, all_variables)
            # self._gc_rule9(df)
            self._compare_net_profit_value_rule9(df, all_variables)
            # self._gc_rule10(df)
            self._Tyear_net_profit_ratio_rule10(df)
            self._gc_rule11(df)
            self._gc_rule12(df, all_variables)
            # self._gc_rule13(df)
            self._cost_ratio_rule11(df, all_variables)


    # 贸易交叉检验变量加工
    def cross_my(self):
        df = self._basic_df()
        dic_df = self._dic_df()
        lite_df = self._lite_counterparty()
        industry = dic_df['template_no'].to_list()[0]
        sale_amt = 0
        max_sale_amt = 0
        flexible_cost = 0
        if df is not None and df.shape[0] > 0:
            if industry == 'X_TRADE':
                # 损益表-营业额
                sale_amt_v1 = 0 if get_answer(df, 'XSEJCBXX_TOneYearSalesVolume') == -9999 else get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = 0
                sale_typ_amt = df[(df['question_no'] == 'JYXX_MSMC_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_typ_prop = df[(df['question_no'] == 'JYXX_MSMC_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_typ_amt) > 0:
                    for i in range(len(sale_typ_amt)):
                        sale_amt_v2 += float(sale_typ_amt[i]) / float(sale_typ_prop[i]) if float(sale_typ_prop[i]) > 0 else 0
                    sale_amt_v2 = sale_amt_v2 / len(sale_typ_amt)
                sale_amt_v3 = 0
                sale_cus_amt = df[(df['question_no'] == 'JYXX_IDC_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_cus_prop = df[(df['question_no'] == 'JYXX_IDC_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_cus_amt) > 0:
                    for i in range(len(sale_cus_amt)):
                        sale_amt_v3 += float(sale_cus_amt[i]) / float(sale_cus_prop[i]) if float(sale_cus_prop[i]) > 0 else 0
                    sale_amt_v3 = sale_amt_v3 / len(sale_cus_amt)
                sale_amt_v4 = 0
                for i in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'], ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt4 = 0 if get_answer(df, i[0]) == -9999 else get_answer(df, i[0])
                    m_list = df[df['question_no'] == i[1]]['answer_content'].tolist()
                    if len(m_list) > 0:
                        prop4 = len(str(m_list[0]).split(','))
                        sale_amt_v4 += amt4 * prop4
                sale_amt_v5 = 0 if get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome') == -9999 else get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
                jylr_lastyearvalue = 0 if get_answer(df, 'JYLR_LastYearValue') == -9999 else get_answer(df, 'JYLR_LastYearValue')
                jylr_netprofit = 0 if get_answer(df, 'JYLR_NetProfit') == -9999 or get_answer(df, 'JYLR_NetProfit') <= 0.000001 else get_answer(df, 'JYLR_NetProfit')
                sale_amt_v6 = jylr_lastyearvalue / jylr_netprofit if jylr_netprofit > 0 else 0
                jyxx_taxreturn = 0 if get_answer(df, 'JYXX_TaxReturn') == -9999 else get_answer(df, 'JYXX_TaxReturn')
                jyxx_occupyratio = 0 if get_answer(df, 'JYXX_OccupyRatio') == -9999 or get_answer(df, 'JYXX_OccupyRatio') <= 0.000001 else get_answer(df, 'JYXX_OccupyRatio')
                sale_amt_v7 = jyxx_taxreturn / jyxx_occupyratio if jyxx_occupyratio > 0 else 0
                stockvalue = 0 if get_answer(df, 'QYZCFL_JYXLDZCCH_StockValue') == -9999 else get_answer(df, 'QYZCFL_JYXLDZCCH_StockValue')
                turnoverdays = 0 if get_answer(df, 'QYZCFL_JYXLDZCCH_TurnoverDays') == -9999 or get_answer(df, 'QYZCFL_JYXLDZCCH_TurnoverDays') <= 0.000001 else get_answer(df, 'QYZCFL_JYXLDZCCH_TurnoverDays')
                stockcost = 0 if get_answer(df, 'XSEJCBXX_StockCost') == -9999 or get_answer(df, 'XSEJCBXX_StockCost') <= 0.000001 else get_answer(df, 'XSEJCBXX_StockCost')
                t1yearsaleamt = 0 if get_answer(df, 'XSEJCBXX_TOneYearSalesVolume') == -9999 or get_answer(df, 'XSEJCBXX_TOneYearSalesVolume') <= 0.000001 else get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v8 = (stockvalue / turnoverdays) * 365 / \
                              (stockcost / t1yearsaleamt) if turnoverdays > 0 and stockcost > 0 and t1yearsaleamt > 0 else 0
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
                    jyxx_export_rebate = 0 if get_answer(df, 'JXYX_EXPORT_REBATE') == -9999 else get_answer(df, 'JXYX_EXPORT_REBATE')
                    jyxx_custome_ratio = 0 if get_answer(df, 'JXYX_CUSTOME_RATIO') == -9999 or get_answer(df, 'JXYX_CUSTOME_RATIO') <= 0.000001 else get_answer(df, 'JXYX_CUSTOME_RATIO')
                    sale_amt_v9 = jyxx_export_rebate / jyxx_custome_ratio if jyxx_custome_ratio > 0 else 0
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
                flexible_cost = 0 if get_answer(df, 'XSEJCBXX_StockCost') == -9999 else get_answer(df, 'XSEJCBXX_StockCost')
            # 损益表-毛利润
            gross_profit = sale_amt - flexible_cost
            # 损益表-毛利润率
            gross_profit_ratio = gross_profit / sale_amt if sale_amt > 0 else 0
            # 损益表-营业固定成本
            fixed_temp1_my = 0 if get_answer(df, 'XSEJCBXX_TotalExpenditureAmount') == -9999 else get_answer(df, 'XSEJCBXX_TotalExpenditureAmount')
            fixed_temp2_my = 0 if get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost') == -9999 else get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost')
            fixed_cost = fixed_temp1_my - flexible_cost - fixed_temp2_my
            # 损益表-其他支出
            other_cost = 0 if get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost') == -9999 else get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost')
            # 损益表-其他收入
            other_income_temp1_my = 0 if get_answer(df, 'GRZCFL_LDZCDWTZ_YearCheckShareAmount') == -9999 else get_answer(df, 'GRZCFL_LDZCDWTZ_YearCheckShareAmount')
            other_income_temp2_my = 0 if get_answer(df, 'QYZCFL_LDZCDWTZ_YearCheckShareAmount') == -9999 else get_answer(df, 'QYZCFL_LDZCDWTZ_YearCheckShareAmount')
            other_income_temp3_my = 0 if get_answer(df, 'JKR_GLXZ_SpouseCheckYearIncome') == -9999 else get_answer(df, 'JKR_GLXZ_SpouseCheckYearIncome')
            other_income = other_income_temp1_my + other_income_temp2_my + other_income_temp3_my
            # 损益表-净利润
            net_profit_value = gross_profit - fixed_cost - other_cost + other_income
            # 损益表-净利润率
            net_profit_ratio = net_profit_value / sale_amt if sale_amt > 0 else 0
            self.variables['profitloss_sale_amt_my'] = sale_amt
            self.variables['profitloss_net_profit_value_my'] = net_profit_value
            self.variables['profitloss_net_profit_ratio_my'] = net_profit_ratio
            # 规则1
            # 借款人和配偶的工商数据持股比例s%与问卷填写的实际持股比例y%存在较大差异

            # 规则2
            # 近一年流水经营性进账收入s万元与去年销售收入y万元存在较大差异
            income_statement_12m_my = 0 if get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome') == -9999 else get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
            result_003_my = abs(income_statement_12m_my / sale_amt - 1) if sale_amt > 0 else -9999.0
            self.variables['income_statement_12m_my'] = income_statement_12m_my
            self.variables['result_003_my'] = result_003_my

            # 规则3
            # 近一年流水经营性进账收入加应收账款折后总金额s万元与去年销售收入y万元存在较大差异
            income_statement_12m_my = 0 if get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome') == -9999 else get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
            receivable_amt_my = 0 if get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue') == -9999 or get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue') <= 0.000001 else get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue')
            income_receivable_amt_my = income_statement_12m_my + receivable_amt_my
            result_004_my = abs(income_receivable_amt_my / sale_amt - 1) if sale_amt > 0 else -9999.0
            self.variables['income_receivable_amt_my'] = income_receivable_amt_my
            self.variables['receivable_amt_my'] = receivable_amt_my
            self.variables['result_004_my'] = result_004_my

            # 规则4
            # 测算去年销售收入s万元与去年销售收入y万元存在较大差异
            result_005_my = abs(max_sale_amt / sale_amt - 1) if sale_amt > 0 else -9999.0
            self.variables['max_sale_amt_my'] = max_sale_amt
            self.variables['result_005_my'] = result_005_my

            # 规则5
            # 根据单项销售模式占比推算的年销售额存在较大差异，最高年销售额s万元，最低年销售额y万元
            temp_list1_1 = df[(df['question_no'] == 'JYXX_MSMC_YearBusinessVolume') &
                              (df['answer_content'] != '')]['answer_content'].astype(float).to_list()
            temp_list1_2 = df[(df['question_no'] == 'JYXX_MSMC_BusinessVolumeProp') &
                              (df['answer_content'] != '')]['answer_content'].astype(float).to_list()
            temp_list1 = []
            if len(temp_list1_1) > 0:
                for i in range(len(temp_list1_1)):
                    sale_amt_temp1 = temp_list1_1[i] / temp_list1_2[i] if temp_list1_2[i] > 0 else 0
                    temp_list1.append(sale_amt_temp1)
                cal_t1_sale_amt_type_max_my = max(temp_list1) if len(temp_list1) > 0 else 0
                cal_t1_sale_amt_type_min_my = min(temp_list1) if len(temp_list1) > 0 else 0
                result_006_my = (cal_t1_sale_amt_type_max_my - cal_t1_sale_amt_type_min_my) / cal_t1_sale_amt_type_max_my \
                    if cal_t1_sale_amt_type_max_my > 0 else 0
                self.variables['cal_T1_sale_amt_type_max_my'] = cal_t1_sale_amt_type_max_my
                self.variables['cal_T1_sale_amt_type_min_my'] = cal_t1_sale_amt_type_min_my
                self.variables['result_006_my'] = result_006_my

            # 规则6
            # 根据下游客户销售额占比推算的年销售额存在较大差异，最高年销售额s万元，最低年销售额y万元
            temp_list2_1 = df[(df['question_no'] == 'JYXX_IDC_YearBusinessVolume') &
                              (df['answer_content'] != '')]['answer_content'].astype(float).to_list()
            temp_list2_2 = df[(df['question_no'] == 'JYXX_IDC_BusinessVolumeProp') &
                              (df['answer_content'] != '')]['answer_content'].astype(float).to_list()
            temp_list2 = []
            if len(temp_list2_1) > 0:
                for i in range(len(temp_list2_1)):
                    sale_amt_temp2 = temp_list2_1[i] / temp_list2_2[i] if temp_list2_2[i] > 0 else 0
                    temp_list2.append(sale_amt_temp2)
                cal_t1_sale_amt_cus_max_my = max(temp_list2) if len(temp_list2) > 0 else 0
                cal_t1_sale_amt_cus_min_my = min(temp_list2) if len(temp_list2) > 0 else 0
                result_007_my = (cal_t1_sale_amt_cus_max_my - cal_t1_sale_amt_cus_min_my) / cal_t1_sale_amt_cus_max_my \
                    if cal_t1_sale_amt_cus_max_my > 0 else 0
                self.variables['cal_T1_sale_amt_cus_max_my'] = cal_t1_sale_amt_cus_max_my
                self.variables['cal_T1_sale_amt_cus_min_my'] = cal_t1_sale_amt_cus_min_my
                self.variables['result_007_my'] = result_007_my

            # 规则7
            # 测算净利润s万元与去年净利润y万元存在较大差异
            net_profit_value_t1_my = 0 if get_answer(df, 'JYLR_LastYearValue') == -9999 or get_answer(df, 'JYLR_LastYearValue') <= 0.000001 else get_answer(df, 'JYLR_LastYearValue')
            result_009_my = abs(
                net_profit_value / net_profit_value_t1_my - 1) if net_profit_value_t1_my > 0 else -9999.0
            self.variables['net_profit_value_T1_my'] = net_profit_value_t1_my
            self.variables['result_009_my'] = result_009_my

            # 规则8
            # 测算的净利润率s%超出行业常规水平，请再次确认并视实际情况做出披露
            self.variables['result_010_my'] = net_profit_ratio

            # 规则9
            # 测算净利润率s%跟净利润率y%存在较大差异
            survey_net_profit_ratio_my = 0 if get_answer(df, 'JYLR_NetProfit') == -9999 else get_answer(df, 'JYLR_NetProfit')
            result_011_my = abs(net_profit_ratio - survey_net_profit_ratio_my)
            self.variables['survey_net_profit_ratio_my'] = survey_net_profit_ratio_my
            self.variables['result_011_my'] = result_011_my

            # 规则10
            # 今年净利润率s % 跟净利润率y % 存在较大差异，请关注成本变化
            profit_end_month = datetime.strptime(self.loan_create_date, '%Y-%m-%d').month
            cal_t0_net_profit_ratio_my1 = 0 if get_answer(df, 'JYLR_NPC_NetProfit') == -9999 or get_answer(df, 'JYLR_NPC_NetProfit') <= 0.000001 else get_answer(df, 'JYLR_NPC_NetProfit')
            cal_t0_net_profit_ratio_my2 = 0 if get_answer(df, 'XSEJCBXX_TYearSalesVolume') == -9999 or get_answer(df, 'XSEJCBXX_TYearSalesVolume') <= 0.000001 else get_answer(df, 'XSEJCBXX_TYearSalesVolume')
            cal_t0_net_profit_ratio_my = cal_t0_net_profit_ratio_my1 / cal_t0_net_profit_ratio_my2 \
                if cal_t0_net_profit_ratio_my2 > 0 else 0
            if profit_end_month > 6:
                result_013_my = abs(cal_t0_net_profit_ratio_my - survey_net_profit_ratio_my)
            else:
                result_013_my = 0
            self.variables['cal_T0_net_profit_ratio_my'] = cal_t0_net_profit_ratio_my
            self.variables['result_013_my'] = result_013_my

            # 规则11
            # 成本占比s%与客户材料佐证成本占比y%存在较大差异
            cal_profit2cost_ratio_my = 1 - net_profit_value_t1_my / sale_amt if sale_amt > 0 else 0
            total_expense_amt_my = 0 if get_answer(df, 'XSEJCBXX_TotalExpenditureAmount') == -9999 else get_answer(df, 'XSEJCBXX_TotalExpenditureAmount')
            cal_t1_cost_ratio_my = total_expense_amt_my / sale_amt if sale_amt > 0 else 0
            result_014_my = abs(cal_profit2cost_ratio_my - cal_t1_cost_ratio_my)
            self.variables['cal_profit2cost_ratio_my'] = cal_profit2cost_ratio_my
            self.variables['cal_T1_cost_ratio_my'] = cal_t1_cost_ratio_my
            self.variables['result_014_my'] = result_014_my

            # 规则12
            # 应收账款对象较集中
            temp_list3 = sorted(df[(df['question_no'] == 'QYZCFL_JYXLDZCYSZK_PresentValue') &
                                   (df['answer_content'] != '')]['answer_content'].astype(float).to_list())
            if len(temp_list3) > 0:
                if len(temp_list3) > 1:
                    first_receivable_amt_my = sorted(temp_list3)[-1]
                    second_receivable_amt_my = sorted(temp_list3)[-2]
                else:
                    first_receivable_amt_my = sorted(temp_list3)[-1]
                    second_receivable_amt_my = 0
                # result_015_1_my = first_receivable_amt_my / receivable_amt_my if \
                #     receivable_amt_my > 0 or first_receivable_amt_my != -9999 else -9999.0
                result_015_1_my = first_receivable_amt_my / receivable_amt_my if \
                    receivable_amt_my > 0 and first_receivable_amt_my != -9999 else -9999.0
                # result_015_2_my = (first_receivable_amt_my + second_receivable_amt_my) / receivable_amt_my \
                #     if receivable_amt_my > 0 or first_receivable_amt_my != -9999 or second_receivable_amt_my != -9999 else -9999.0
                receivable_amt_my_top2 = 0
                if first_receivable_amt_my != -9999:
                    receivable_amt_my_top2 += first_receivable_amt_my
                if second_receivable_amt_my != -9999:
                    receivable_amt_my_top2 += second_receivable_amt_my
                result_015_2_my = receivable_amt_my_top2 / receivable_amt_my \
                    if receivable_amt_my > 0 and receivable_amt_my_top2 != 0 else -9999.0
                self.variables['first_receivable_amt_my'] = first_receivable_amt_my
                self.variables['second_receivable_amt_my'] = second_receivable_amt_my
                self.variables['result_015_1_my'] = result_015_1_my
                self.variables['result_015_2_my'] = result_015_2_my

            # 规则13
            # 账龄1年以上的应收账款占比较高
            temp_df = df[df['question_no'].isin(['QYZCFL_JYXLDZCYSZK_PresentValue', 'QYZCFL_JYXLDZCYSZK_AccountAge'])]
            if temp_df.shape[0] > 0:
                data = unstack_df(temp_df, 'question_no', 'answer_content', 'row_num')
                receivable_amt_12m_my = data[data['QYZCFL_JYXLDZCYSZK_AccountAge'].astype(int) > 12]['QYZCFL_JYXLDZCYSZK_PresentValue'].astype(float).sum()
                result_016_my = receivable_amt_12m_my / receivable_amt_my if receivable_amt_my > 0 else -9999.0
                self.variables['receivable_amt_12m_my'] = receivable_amt_12m_my
                self.variables['result_016_my'] = result_016_my

            # 规则14
            # 下游与流水下游交易对手存在较大差异
            survey_income_lst = df[(df['question_no'] == 'JYXX_IDC_CusName') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
            lite_income_lst = lite_df['income'].to_list()
            self.variables['result_019_my_temp1'] = lite_income_lst
            self.variables['result_019_my_temp2'] = survey_income_lst
            if len(survey_income_lst) > 0 and len(lite_income_lst) > 0:
                result_019_my = 0
                for i in survey_income_lst:
                    if i in lite_income_lst:
                        result_019_my += 1
                self.variables['result_019_my'] = result_019_my
            else:
                self.variables['result_019_my'] = 0

            # 规则15
            # 测算出口营业额s万元与去年出口营业额y万元存在较大差异
            channel_name_lst = df[(df['question_no'] == 'JXYX_SALE_CHANNELName') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            export_rebate = 0 if get_answer(df, 'JXYX_EXPORT_REBATE') == - 9999 else get_answer(df, 'JXYX_EXPORT_REBATE')
            custom_ratio = 0 if get_answer(df, 'JXYX_CUSTOME_RATIO') == - 9999 or get_answer(df, 'JXYX_CUSTOME_RATIO') <= 0.000001 else get_answer(df, 'JXYX_CUSTOME_RATIO')
            if ('其他' in channel_name_lst or '间接出口' in channel_name_lst) and len(channel_name_lst) > 0:
                cal_export_amt_my = -9999
                survey_export_amt_my = -9999
                result_020_my = -9999
            else:
                cal_export_amt_my = export_rebate / custom_ratio if custom_ratio > 0 else 0
                survey_export_amt_my = 0 if get_answer(df, 'JXYX_SALE_YearBusinessVolume') == -9999 or get_answer(df, 'JXYX_SALE_YearBusinessVolume') <= 0.000001 else get_answer(df, 'JXYX_SALE_YearBusinessVolume')
                result_020_my = abs(cal_export_amt_my / survey_export_amt_my - 1) if survey_export_amt_my > 0 else 0
            self.variables['cal_export_amt_my'] = cal_export_amt_my
            self.variables['survey_export_amt_my'] = survey_export_amt_my
            self.variables['result_020_my'] = result_020_my


    def cross_fw(self, all_variables):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            # 企业主体，无需校验
            if self.user_type != 'COMPANY':
                self._stock_ratio_rule1(df)
            self._fw_rule2(df, all_variables)
            self._fw_rule3(df, all_variables)
            self._fw_rule4(df)
            self._fw_rule5(df, all_variables)
            # self._fw_rule6(df)
            # self._fw_rule7(df)
            self._net_profit_value_rule7(df, all_variables)
            # self._fw_rule8(df)
            self._net_profit_ratio_rule8(df, all_variables)
            # self._fw_rule9(df)
            self._compare_net_profit_value_rule9(df, all_variables)
            # self._fw_rule10(df)
            self._Tyear_net_profit_ratio_rule10(df)
            # self._fw_rule11(df)
            self._cost_ratio_rule11(df, all_variables)
            # self._fw_rule12(df)
            self._receivable_concentration_rule12(df)
            # self._fw_rule13(df)
            self._receivable_age_rule13(df)
            # self._fw_rule14(df)
            # self._fw_rule15(df)

    def _gc_rule2(self, df, all_variables):
        '''
        近一年流水经营性进账收入s万元与去年销售额y万元存在较大差异
        a1:income_statement_12m_gc
        a2:profitloss_sale_amt_gc
        c:result_003_gc
        '''
        income_12m = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
        running_water = get_answer(df, 'XSEJCBXX_RunningWaterAmount')
        if income_12m==-9999:
            return
        if running_water != -9999 and income_12m != -9999:
            income_statement_12m_gc = income_12m - running_water
        else:
            income_statement_12m_gc = income_12m
        profitloss_sale_amt_gc = all_variables['variables']['profitloss_sale_amt']
        if profitloss_sale_amt_gc == 0 or income_12m == -9999:
            return
        result_003_gc = abs(income_statement_12m_gc / profitloss_sale_amt_gc - 1)
        self.variables['income_statement_12m_gc'] = income_statement_12m_gc
        self.variables['profitloss_sale_amt_gc'] = profitloss_sale_amt_gc
        self.variables['result_003_gc'] = result_003_gc

    def _gc_rule3(self, df, all_variables):
        '''
        近一年流水经营性进账收入加应收账款折后总金额s万元与去年销售额y万元存在较大差异
        a1:income_statement_12m_gc
        a2:receivable_amt_gc
        a3:profitloss_sale_amt_gc
        c:result_004_gc
        '''
        income_12m = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
        running_water = get_answer(df, 'XSEJCBXX_RunningWaterAmount')
        if income_12m==-9999:
            return
        if running_water != -9999 and income_12m != -9999:
            income_statement_12m_gc = income_12m - running_water
        else:
            income_statement_12m_gc = income_12m
        receivable_amt_gc = get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue')
        if receivable_amt_gc != -9999:
            income_receivable_amt_gc = income_statement_12m_gc + receivable_amt_gc
        else:
            income_receivable_amt_gc = income_statement_12m_gc
        profitloss_sale_amt_gc = all_variables['variables']['profitloss_sale_amt']
        if profitloss_sale_amt_gc == 0:
            return
        result_004_gc = abs(income_receivable_amt_gc / profitloss_sale_amt_gc - 1)
        self.variables['income_receivable_amt_gc'] = income_receivable_amt_gc
        self.variables['profitloss_sale_amt_gc'] = profitloss_sale_amt_gc
        self.variables['result_004_gc'] = result_004_gc

    def _gc_rule6(self, df, all_variables):
        '''
        测算去年营业收入s万元与去年营业收入y万元存在较大差异
        a1:a1_sale_amt_gc
        a2:a2_sale_amt_gc
        a3:a3_sale_amt_gc
        a4:a4_sale_amt_gc
        a5:a5_sale_amt_gc
        an:max_sale_amt_gc
        b:profitloss_sale_amt_gc
        c:result_007_gc
        '''
        a1_sale_amt_gc = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')  # E模块 T-1年营业额
        self.variables['a1_sale_amt_gc'] = a1_sale_amt_gc
        a2_sale_amt_gc = get_answer(df, 'JYXX_BAP_LastYearFinishQuantity')  # sum(E模块 T-1年完工工程量)
        self.variables['a2_sale_amt_gc'] = a2_sale_amt_gc
        # D模块 sum(淡季月份数*淡季月均销售额+旺季月份数*旺季月均销售额+平季月份数*平季月均销售额)
        a3_sale_amt_gc = 0
        if df[df['question_no'] == 'JYDWJ_IsLowBusySeason']['answer_content'].iloc[0] == '是':
            for m in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'],
                      ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                      ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                amt3 = get_answer(df, m[0])
                m_list = df[df['question_no'] == m[1]]['answer_content'].tolist()
                if len(m_list) > 0:
                    prop3 = str(m_list[0]).count('月')
                    a3_sale_amt_gc += amt3 * prop3
        else:
            # 平季月均销售额*12个月
            a3_sale_amt_gc += get_answer(df,'JYDWJ_FS_MonSale')*12
        self.variables['a3_sale_amt_gc'] = a3_sale_amt_gc
        # C模块 T-1年纳税申报额是多少（万元）/C模块 开票金额占总销售额的比例（%）
        a4_sale_amt_gc = 0
        if if_question_exist(df, 'JYXX_TaxReturn'):
            tax_amount = get_answer(df, 'JYXX_TaxReturn')
            tax_ratio = get_answer(df, 'JYXX_OccupyRatio')
            if tax_ratio != 0:
                a4_sale_amt_gc = tax_amount / tax_ratio
            else:
                a4_sale_amt_gc = -9999.0
            self.variables['a4_sale_amt_gc'] = a4_sale_amt_gc
        # F模块 T-1年净利润金额/F模块 净利率
        a5_sale_amt_gc = 0
        last_net_amt = get_answer(df, 'JYLR_LastYearValue')
        net_profit = get_answer(df, 'JYLR_NetProfit')
        if net_profit != 0:
            a5_sale_amt_gc = last_net_amt / net_profit
        else:
            a5_sale_amt_gc = -9999.0
        self.variables['a5_sale_amt_gc'] = a5_sale_amt_gc
        profitloss_sale_amt_gc = all_variables['variables']['profitloss_sale_amt']
        if profitloss_sale_amt_gc == 0:
            return
        result_006_gc_list = []
        for item in [a1_sale_amt_gc, a2_sale_amt_gc, a3_sale_amt_gc, a4_sale_amt_gc, a5_sale_amt_gc]:
            if item > 0:
                result_006_gc_list.append(abs(item / profitloss_sale_amt_gc - 1))
        self.variables['max_sale_amt_gc'] = max(
            [a1_sale_amt_gc, a2_sale_amt_gc, a3_sale_amt_gc, a4_sale_amt_gc, a5_sale_amt_gc])
        self.variables['result_007_gc'] = max(result_006_gc_list) if len(result_006_gc_list) > 0 else 0

    def _gc_rule11(self, df):
        '''
        项目单项测算应收款额s万元与工程应收账款金额y万元存在较大差异
        a1n:cal_receivable_each_amt_gc
        a2n:survey_receivable_each_amt_gc
        c:result_014_gc
        '''
        temp_1_df = df[df['question_no'].isin(
            ['JYXX_BAP_ProjectName', 'JYXX_BAP_LastYearFinishQuantity', 'JYXX_BAP_LastYearCollectedAmount'])]
        project_df = unstack_df(temp_1_df, 'question_no', 'answer_content', 'row_num')
        if project_df.empty:
            return
        project_df['JYXX_BAP_LastYearFinishQuantity']=project_df['JYXX_BAP_LastYearFinishQuantity'].astype(float)
        project_df['JYXX_BAP_LastYearCollectedAmount'] = project_df['JYXX_BAP_LastYearCollectedAmount'].astype(float)
        project_df['receivable_amt'] = project_df.apply(
            lambda x: x['JYXX_BAP_LastYearFinishQuantity'] - x['JYXX_BAP_LastYearCollectedAmount'], axis=1)
        temp_2_df = df[
            df['question_no'].isin(['QYZCFL_JYXLDZCYSZK_ProjectName', 'QYZCFL_JYXLDZCYSZK_ReceivableAmount'])]
        receivable_df = unstack_df(temp_2_df, 'question_no', 'answer_content', 'row_num')
        if receivable_df.empty:
            return
        merge_df = project_df.merge(receivable_df, left_on=['JYXX_BAP_ProjectName'],
                                    right_on=['QYZCFL_JYXLDZCYSZK_ProjectName'], how='inner')
        if merge_df.empty:
            return
        merge_df['receivable_amt'] = merge_df['receivable_amt'].astype(float)
        merge_df['QYZCFL_JYXLDZCYSZK_ReceivableAmount'] = merge_df['QYZCFL_JYXLDZCYSZK_ReceivableAmount'].astype(float)
        merge_df['diff_ratio'] = merge_df.apply(
            lambda x: x['receivable_amt'] / x['QYZCFL_JYXLDZCYSZK_ReceivableAmount'] - 1 if x[
                                                                                                'QYZCFL_JYXLDZCYSZK_ReceivableAmount'] != 0 else 0,
            axis=1)
        merge_df = merge_df.sort_values(by=['diff_ratio'], ascending=False).reset_index(drop=True)
        cal_receivable_each_amt_gc = merge_df.loc[0, 'receivable_amt']
        survey_receivable_each_amt_gc = merge_df.loc[0, 'QYZCFL_JYXLDZCYSZK_ReceivableAmount']
        result_014_gc = merge_df.loc[0, 'diff_ratio']
        self.variables['cal_receivable_each_amt_gc'] = cal_receivable_each_amt_gc
        self.variables['survey_receivable_each_amt_gc'] = survey_receivable_each_amt_gc
        self.variables['result_014_gc'] = result_014_gc

    def _gc_rule12(self, df, all_variables):
        '''
        人工工资占比不匹配行业常规水平，请关注
        c:result_015_gc
        '''
        salary_amt = get_answer(df, 'XSEJCBXX_WagesCost')
        sale_amt = all_variables['variables']['profitloss_sale_amt']
        if sale_amt == 0:
            return
        result_015_gc = salary_amt / sale_amt
        self.variables['result_015_gc'] = result_015_gc

    def _stock_ratio_rule1(self, df):
        '''
        借款人和配偶的工商数据持股比例s%与问卷填写的实际持股比例y%存在较大差异 c>10%
        a1: check_fundratio_fw
        a2: survey_fundratio_fw
        c: result_001_fw
        '''
        check_fundratio_fw = self._check_fundratio_fw(df)
        survey_fundratio_fw = \
            df[df['question_no'] == 'JYLS_MainAndSpouseShareholdingRatio']['answer_content'].to_list()[0]
        survey_fundratio_fw = float(survey_fundratio_fw)
        if pd.isnull(check_fundratio_fw):
            return
        if check_fundratio_fw == -9999 or survey_fundratio_fw == -9999:
            return
        result_001_fw = abs(float(check_fundratio_fw) - float(survey_fundratio_fw))
        # 服务行业
        if self.variables['template_no'] == 'X_SERVICE':
            self.variables['check_fundratio_fw'] = check_fundratio_fw
            self.variables['survey_fundratio_fw'] = survey_fundratio_fw
            self.variables['result_001_fw'] = result_001_fw
        elif self.variables['template_no'] == 'X_INDUSTRY':
            self.variables['check_fundratio_gc'] = check_fundratio_fw
            self.variables['survey_fundratio_gc'] = survey_fundratio_fw
            self.variables['result_001_gc'] = result_001_fw
        elif self.variables['template_no'] == 'X_TRADE':
            self.variables['check_fundratio_my'] = check_fundratio_fw
            self.variables['survey_fundratio_my'] = survey_fundratio_fw
            self.variables['result_001_my'] = result_001_fw
        elif self.variables['template_no'] == 'X_MANUFACTURE':
            self.variables['check_fundratio_zz'] = check_fundratio_fw
            self.variables['survey_fundratio_zz'] = survey_fundratio_fw
            self.variables['result_001_zz'] = result_001_fw
        elif self.variables['template_no'] == 'X_UNIVERSAL':
            self.variables['check_fundratio_xty'] = check_fundratio_fw
            self.variables['survey_fundratio_xty'] = survey_fundratio_fw
            self.variables['result_001_xty'] = result_001_fw
        else:
            return

    def _fw_rule2(self, df, all_variables):
        '''
        近一年流水经营性进账收入s万元与去年营业收入y万元存在较大差异 c>30%
        a1:income_statement_12m_fw
        a2:profitloss_sale_amt_fw
        c:result_003_fw
        '''
        income_statement_12m_fw = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
        profitloss_sale_amt_fw = all_variables['variables']['profitloss_sale_amt']
        if profitloss_sale_amt_fw == 0 or income_statement_12m_fw == -9999:
            return
        result_003_fw = abs(income_statement_12m_fw / profitloss_sale_amt_fw - 1)
        self.variables['income_statement_12m_fw'] = income_statement_12m_fw
        self.variables['profitloss_sale_amt_fw'] = profitloss_sale_amt_fw
        self.variables['result_003_fw'] = result_003_fw

    def _fw_rule3(self, df, all_variables):
        '''
        近一年流水经营性进账收入加应收账款折后总金额s万元与去年营业收入y万元存在较大差异
        a1:income_statement_12m_fw
        a2:receivable_amt_fw
        a3:profitloss_sale_amt_fw
        c:result_004_fw
        '''
        income_statement_12m_fw = get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
        receivable_amt_fw = get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue')
        if income_statement_12m_fw==-9999:
            return
        if receivable_amt_fw!=-9999:
            income_receivable_amt_fw = income_statement_12m_fw + receivable_amt_fw
        else:
            income_receivable_amt_fw = income_statement_12m_fw
        profitloss_sale_amt_fw = all_variables['variables']['profitloss_sale_amt']
        if profitloss_sale_amt_fw == 0 or income_receivable_amt_fw == -9999:
            return
        result_004_fw = abs(income_receivable_amt_fw / profitloss_sale_amt_fw - 1)
        self.variables['income_receivable_amt_fw'] = income_receivable_amt_fw
        self.variables['profitloss_sale_amt_fw'] = profitloss_sale_amt_fw
        self.variables['result_004_fw'] = result_004_fw

    def _fw_rule4(self, df):
        '''
        盈亏平衡点s万元与去年营业支出总额y万元存在较大差异
        a1:survey_bal_point_fw
        a2:survey_T1_cost_amt_fw
        c:result_005_fw
        '''
        survey_bal_point_fw = get_answer(df, 'XSEJCBXX_HowMuchBreakEven')
        survey_T1_cost_amt_fw = get_answer(df, 'XSEJCBXX_TotalExpenditureAmount')
        self.variables['survey_T1_cost_amt_fw'] = survey_T1_cost_amt_fw
        if survey_bal_point_fw == -9999 or survey_bal_point_fw <= 0.000001:
            self.variables['survey_bal_point_fw'] = survey_bal_point_fw
            self.variables['result_005_fw'] = -9999
            return
        result_005_fw = abs(survey_T1_cost_amt_fw / survey_bal_point_fw - 1)
        self.variables['survey_bal_point_fw'] = survey_bal_point_fw
        self.variables['result_005_fw'] = result_005_fw

    def _fw_rule5(self, df, all_variables):
        '''
        测算去年营业收入s万元与去年营业收入y万元存在较大差异
        a1:a1_sale_amt_fw
        a2:a2_sale_amt_fw
        a3:a3_sale_amt_fw
        a4:a4_sale_amt_fw
        a5:a5_sale_amt_fw
        a6:a6_sale_amt_fw
        an:max_sale_amt_fw
        b:profitloss_sale_amt_fw
        c:result_006_fw
        '''
        a1_sale_amt_fw = get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')  # E模块 T-1年营业额
        self.variables['a1_sale_amt_fw'] = a1_sale_amt_fw
        a2_sale_amt_fw = get_answer(df, 'JYXX_NOS_LastYearSale')  # sum(C模块 店面T-1年销售额（列表项）)
        self.variables['a2_sale_amt_fw'] = a2_sale_amt_fw
        # a3_sale_amt_fw=get_answer(df,'') #  avg(C模块 收款渠道T-1年销售额（列表项）/ C模块 收款渠道T-1年收款占比（列表项））
        # D模块 sum(淡季月份数*淡季月均销售额+旺季月份数*旺季月均销售额+平季月份数*平季月均销售额)
        a4_sale_amt_fw = 0
        if df[df['question_no'] == 'JYDWJ_IsLowBusySeason']['answer_content'].iloc[0] == '是':
            for m in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'],
                      ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                      ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                amt3 = get_answer(df, m[0])
                m_list = df[df['question_no'] == m[1]]['answer_content'].tolist()
                if len(m_list) > 0:
                    prop3 = str(m_list[0]).count('月')
                    a4_sale_amt_fw += amt3 * prop3
        else:
            a4_sale_amt_fw += get_answer(df,'JYDWJ_FS_MonSale')*12
        self.variables['a4_sale_amt_fw'] = a4_sale_amt_fw
        # C模块 T-1年纳税申报额是多少（万元）/C模块 开票金额占总销售额的比例（%）
        a5_sale_amt_fw = 0
        if if_question_exist(df, 'JYXX_TaxReturn'):
            tax_amount = get_answer(df, 'JYXX_TaxReturn')
            tax_ratio = get_answer(df, 'JYXX_OccupyRatio')
            if tax_ratio != 0:
                a5_sale_amt_fw = tax_amount / tax_ratio
            else:
                a5_sale_amt_fw = -9999.0
            self.variables['a5_sale_amt_fw'] = a5_sale_amt_fw
        # F模块 T-1年净利润金额/F模块 净利率
        a6_sale_amt_fw = 0
        last_net_amt = get_answer(df, 'JYLR_LastYearValue')
        net_profit = get_answer(df, 'JYLR_NetProfit')
        if net_profit != 0:
            a6_sale_amt_fw = last_net_amt / net_profit
        else:
            a6_sale_amt_fw = -9999.0
        self.variables['a6_sale_amt_fw'] = a6_sale_amt_fw
        profitloss_sale_amt_fw = all_variables['variables']['profitloss_sale_amt']
        if profitloss_sale_amt_fw == 0:
            return
        result_006_fw_list = []
        for item in [a1_sale_amt_fw, a2_sale_amt_fw, a4_sale_amt_fw, a5_sale_amt_fw, a6_sale_amt_fw]:
            if item > 0:
                result_006_fw_list.append(abs(item / profitloss_sale_amt_fw - 1))
        self.variables['max_sale_amt_fw'] = max(
            [a1_sale_amt_fw, a2_sale_amt_fw, a4_sale_amt_fw, a5_sale_amt_fw, a6_sale_amt_fw])
        self.variables['result_006_fw'] = max(result_006_fw_list) if len(result_006_fw_list) > 0 else 0

    def _net_profit_value_rule7(self, df, all_variables):
        '''
        测算净利润s万元与去年净利润y万元存在较大差异
        a1:profitloss_net_profit_value_fw
        a2:net_profit_value_T1_fw
        c:result_008_fw
        '''
        profitloss_net_profit_value_fw = all_variables['variables']['profitloss_net_profit_amt']
        net_profit_value_T1_fw = get_answer(df, 'JYLR_LastYearValue')
        if net_profit_value_T1_fw == 0 or profitloss_net_profit_value_fw == 0 or profitloss_net_profit_value_fw == -9999:
            return
        result_008_fw = abs(profitloss_net_profit_value_fw / net_profit_value_T1_fw - 1)
        if self.variables['template_no'] == 'X_SERVICE':
            self.variables['profitloss_net_profit_value_fw'] = profitloss_net_profit_value_fw
            self.variables['result_008_fw'] = result_008_fw
            self.variables['net_profit_value_T1_fw'] = net_profit_value_T1_fw
        elif self.variables['template_no'] == 'X_INDUSTRY':
            self.variables['profitloss_net_profit_value_gc'] = profitloss_net_profit_value_fw
            self.variables['result_009_gc'] = result_008_fw
            self.variables['net_profit_value_T1_gc'] = net_profit_value_T1_fw
        else:
            return

    def _net_profit_ratio_rule8(self, df, all_variables):
        '''
        测算的净利润率s%超出行业常规水平，请再次确认并视实际情况做出披露
        a:profitloss_net_profit_ratio_fw
        c:result_009_fw
        '''
        profitloss_net_profit_ratio_fw = all_variables['variables']['profitloss_net_profit_ratio']
        result_009_fw = profitloss_net_profit_ratio_fw
        if self.variables['template_no'] == 'X_SERVICE':
            self.variables['profitloss_net_profit_ratio_fw'] = profitloss_net_profit_ratio_fw
            self.variables['result_009_fw'] = result_009_fw
        elif self.variables['template_no'] == 'X_INDUSTRY':
            self.variables['profitloss_net_profit_ratio_fw'] = profitloss_net_profit_ratio_fw
            self.variables['result_010_gc'] = result_009_fw
        else:
            return

    def _compare_net_profit_value_rule9(self, df, all_variables):
        '''
        测算净利润率s%跟净利润率y%存在较大差异；
        a1:profitloss_net_profit_ratio_fw
        b:survey_net_profit_ratio_fw
        c:result_010_fw
        '''
        profitloss_net_profit_ratio_fw = all_variables['variables']['profitloss_net_profit_ratio']
        survey_net_profit_ratio_fw = get_answer(df, 'JYLR_NetProfit')
        result_010_fw = abs(profitloss_net_profit_ratio_fw - survey_net_profit_ratio_fw)
        if self.variables['template_no'] == 'X_SERVICE':
            self.variables['result_010_fw'] = result_010_fw
            self.variables['profitloss_net_profit_ratio_fw'] = profitloss_net_profit_ratio_fw
            self.variables['survey_net_profit_ratio_fw'] = survey_net_profit_ratio_fw
        elif self.variables['template_no'] == 'X_INDUSTRY':
            self.variables['result_011_gc'] = result_010_fw
            self.variables['profitloss_net_profit_ratio_gc'] = profitloss_net_profit_ratio_fw
            self.variables['survey_net_profit_ratio_gc'] = survey_net_profit_ratio_fw
        else:
            return

    def _Tyear_net_profit_ratio_rule10(self, df):
        '''
        今年净利润率s%跟净利润率y%存在较大差异，请关注成本变化
        a1:cal_T0_net_profit_ratio_fw
        a2:survey_net_profit_ratio_fw
        c:result_012_fw
        '''
        net_amt = get_answer(df, 'JYLR_NPC_NetProfit')
        sale_amt = get_answer(df, 'XSEJCBXX_TYearSalesVolume')
        if sale_amt == -9999 or sale_amt == 0:
            return
        cal_T0_net_profit_ratio_fw = net_amt / sale_amt
        survey_net_profit_ratio_fw = get_answer(df, 'JYLR_NetProfit')
        result_012_fw = abs(
            cal_T0_net_profit_ratio_fw - survey_net_profit_ratio_fw) if survey_net_profit_ratio_fw > 0 else -9999
        if self.variables['template_no'] == 'X_SERVICE':
            self.variables['result_012_fw'] = result_012_fw
            self.variables['cal_T0_net_profit_ratio_fw'] = cal_T0_net_profit_ratio_fw
            self.variables['survey_net_profit_ratio_fw'] = survey_net_profit_ratio_fw
        elif self.variables['template_no'] == 'X_INDUSTRY':
            self.variables['result_013_gc'] = result_012_fw
            self.variables['cal_T0_net_profit_ratio_gc'] = cal_T0_net_profit_ratio_fw
            self.variables['survey_net_profit_ratio_gc'] = survey_net_profit_ratio_fw

    def _cost_ratio_rule11(self, df, all_variables):
        '''
        成本占比s%与客户材料佐证成本占比y%存在较大差异
        a1:cal_profit2cost_ratio_fw
        a2:cal_T1_cost_ratio_fw
        b:profitloss_sale_amt_fw
        c:result_013_fw
        '''
        last_sale_amt = all_variables['variables']['profitloss_sale_amt']
        if last_sale_amt == 0:
            return
        cal_profit2cost_ratio_fw = 1 - get_answer(df, 'JYLR_LastYearValue') / last_sale_amt
        cal_T1_cost_ratio_fw = get_answer(df, 'XSEJCBXX_TotalExpenditureAmount') / last_sale_amt
        profitloss_sale_amt_fw = last_sale_amt
        result_013_fw = abs(cal_profit2cost_ratio_fw - cal_T1_cost_ratio_fw)
        if self.variables['template_no'] == 'X_SERVICE':
            self.variables['result_013_fw'] = result_013_fw
            self.variables['profitloss_sale_amt_fw'] = profitloss_sale_amt_fw
            self.variables['cal_profit2cost_ratio_fw'] = cal_profit2cost_ratio_fw
            self.variables['cal_T1_cost_ratio_fw'] = cal_T1_cost_ratio_fw
        elif self.variables['template_no'] == 'X_INDUSTRY':
            self.variables['result_016_gc'] = result_013_fw
            self.variables['profitloss_sale_amt_gc'] = profitloss_sale_amt_fw
            self.variables['cal_profit2cost_ratio_gc'] = cal_profit2cost_ratio_fw
            self.variables['cal_T1_cost_ratio_gc'] = cal_T1_cost_ratio_fw

    def _receivable_concentration_rule12(self, df):
        '''
        应收账款对象较集中
        a1:1st_receivable_amt_fw
        a2:2nd_receivable_amt_fw
        b:receivable_amt_fw  # 其他函数中已赋值
        c1:result_014_1_fw
        c2:result_014_2_fw
        '''
        temp_df = unstack_df(df[df['question_no'].isin(['QYZCFL_JYXLDZCYSZK_PresentValue'])], 'question_no',
                             'answer_content', 'row_num')
        if temp_df.empty:
            return
        temp_df['QYZCFL_JYXLDZCYSZK_PresentValue']=temp_df['QYZCFL_JYXLDZCYSZK_PresentValue'].astype(float)
        temp_df = temp_df.sort_values(by='QYZCFL_JYXLDZCYSZK_PresentValue', ascending=False).reset_index(drop=True)
        first_receivable_amt_fw = 0
        second_receivable_amt_fw = 0
        receivable_amt_fw = get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue')
        if temp_df.shape[0] > 0:
            first_receivable_amt_fw = float(temp_df.loc[0, 'QYZCFL_JYXLDZCYSZK_PresentValue'])
            if self.variables['template_no'] == 'X_SERVICE':
                self.variables['result_014_1_fw'] = first_receivable_amt_fw / receivable_amt_fw if receivable_amt_fw>0 else 0
            elif self.variables['template_no'] == 'X_INDUSTRY':
                self.variables['result_005_1_gc'] = first_receivable_amt_fw / receivable_amt_fw if receivable_amt_fw>0 else 0
            else:
                pass
        if temp_df.shape[0] > 1:
            second_receivable_amt_fw = float(temp_df.loc[1, 'QYZCFL_JYXLDZCYSZK_PresentValue'])
            result_014_2_fw = (first_receivable_amt_fw + second_receivable_amt_fw) / receivable_amt_fw if receivable_amt_fw>0 else 0
            if self.variables['template_no'] == 'X_SERVICE':
                self.variables['result_014_2_fw'] = result_014_2_fw
            elif self.variables['template_no'] == 'X_INDUSTRY':
                self.variables['result_005_2_gc'] = result_014_2_fw
            else:
                return

    def _receivable_age_rule13(self, df):
        '''
        账龄1年以上的应收账款占比较高
        a1:receivable_amt_12m_fw
        b:receivable_amt_fw
        c:result_015_fw
        '''
        receivable_amt_fw = get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue')
        if receivable_amt_fw == -9999 or receivable_amt_fw == 0:
            return
        temp_df = unstack_df(
            df[df['question_no'].isin(['QYZCFL_JYXLDZCYSZK_PresentValue', 'QYZCFL_JYXLDZCYSZK_AccountAge'])],
            'question_no', 'answer_content', 'row_num')
        if temp_df.empty:
            return
        temp_df['QYZCFL_JYXLDZCYSZK_AccountAge'] = temp_df['QYZCFL_JYXLDZCYSZK_AccountAge'].astype(float)
        receivable_amt_12m_fw = temp_df[temp_df['QYZCFL_JYXLDZCYSZK_AccountAge'] > 12][
            'QYZCFL_JYXLDZCYSZK_PresentValue'].astype(float).sum()
        result_015_fw = receivable_amt_12m_fw / receivable_amt_fw if receivable_amt_fw > 0 else -9999
        if self.variables['template_no'] == 'X_SERVICE':
            self.variables['receivable_amt_12m_fw'] = receivable_amt_12m_fw
            self.variables['receivable_amt_fw'] = receivable_amt_fw
            self.variables['result_015_fw'] = result_015_fw
        elif self.variables['template_no'] == 'X_INDUSTRY':
            self.variables['receivable_amt_12m_gc'] = receivable_amt_12m_fw
            self.variables['receivable_amt_gc'] = receivable_amt_fw
            self.variables['result_006_gc'] = result_015_fw
        else:
            return

    def _check_fundratio_fw(self, df):
        '''
        # 借款人、配偶持股比例加总（工商数据）
        '''
        sql1 = ''' 
                        SELECT report_req_no FROM risk_report_record 
                        WHERE relation = 'MAIN' and product_code = '03002' 
                        and out_apply_no = %(app_no)s order by id desc limit 1
                        '''
        df1 = sql_to_df(sql1, params={"app_no": self.full_msg['strategyParam']['operaNo']})
        if df1.shape[0] == 0:
            return None
        report_req_no = df1['report_req_no'].to_list()[0]
        sql = '''
        SELECT report_req_no,created_date,
            resp
            FROM biz_strategy_request
            WHERE report_req_no IN (
            SELECT report_req_no FROM report_request WHERE product_code='03002'
             and report_req_no = %(report_req_no)s 
             AND request_status='DONE' 
             and OUT_APPLY_NO=%(app_no)s
            )
            AND product_code = '03002'
            AND data_type = 'STRATEGY_RESULT'
            order by created_date desc limit 1
        '''
        basic_share_df = sql_to_df(sql, params={'app_no': self.full_msg['strategyParam']['operaNo'],
                                                'report_req_no': report_req_no}, db='defensor')
        if not basic_share_df.empty:
            basic_share_df['basic_share_ent_name']=jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),"$.commonDetail.basic.basic_share_ent_name")
            basic_share_df['basic_share_funded_ratio'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),"$.commonDetail.basic.basic_share_funded_ratio")
            basic_share_df['basic_share_holder_name'] = jsonpath.jsonpath(json.loads(basic_share_df['resp'][0]),
                                                       "$.commonDetail.basic.basic_share_holder_name")
            basic_share_df = pd.DataFrame({'basic_share_ent_name': ast.literal_eval(str(basic_share_df['basic_share_ent_name'][0])),
                                           'basic_share_funded_ratio': ast.literal_eval(str(basic_share_df['basic_share_funded_ratio'][0])),
                                           'basic_share_holder_name': ast.literal_eval(str(basic_share_df['basic_share_holder_name'][0]))})
            # 主营企业
            main_enterprise = df[df['question_no'] == 'DKGK_MainEnterprise']['answer_content'].to_list()[0]
            basic_share_df = basic_share_df[basic_share_df['basic_share_ent_name'] == main_enterprise]
            target_list = [self.user_name]
            # 配偶
            query_data = self.full_msg.get('strategyParam').get('queryData')
            for data in query_data:
                name = data.get("name")
                relation = data.get("relation")
                if relation == 'SPOUSE':
                    target_list.append(name)
            check_fundratio_fw = basic_share_df[basic_share_df['basic_share_holder_name'].isin(target_list)][
                'basic_share_funded_ratio'].sum()
            return check_fundratio_fw
        else:
            return None

    def cross_sc(self):
        df = self._basic_df()
        dic_df = self._dic_df()
        lite_df = self._lite_counterparty()
        industry = dic_df['template_no'].to_list()[0]
        sale_amt = 0
        max_sale_amt = 0
        flexible_cost = 0
        if df is not None and df.shape[0] > 0:
            if industry == 'X_MANUFACTURE':
                # 损益表-营业额
                sale_amt_v1 = 0 if get_answer(df, 'XSEJCBXX_TOneYearSalesVolume') == -9999 else get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = 0
                sale_typ_amt = df[(df['question_no'] == 'JYXX_BT_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_typ_prop = df[(df['question_no'] == 'JYXX_BT_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_typ_amt) > 0:
                    for i in range(len(sale_typ_amt)):
                        sale_amt_v2 += float(sale_typ_amt[i]) / float(sale_typ_prop[i]) if float(sale_typ_prop[i]) > 0 else 0
                    sale_amt_v2 = sale_amt_v2 / len(sale_typ_amt)
                sale_amt_v3 = 0
                sale_cus_amt = df[(df['question_no'] == 'JYXX_LPC_YearBusinessVolume') &
                                  (df['answer_content'] != '')]['answer_content'].to_list()
                sale_cus_prop = df[(df['question_no'] == 'JYXX_LPC_BusinessVolumeProp') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
                if len(sale_cus_amt) > 0:
                    for i in range(len(sale_cus_amt)):
                        sale_amt_v3 += float(sale_cus_amt[i]) / float(sale_cus_prop[i]) if float(sale_cus_prop[i]) > 0 else 0
                    sale_amt_v3 = sale_amt_v3 / len(sale_cus_amt)
                sale_amt_v4 = 0
                for i in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'], ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt4 = 0 if get_answer(df, i[0]) == -9999 else get_answer(df, i[0])
                    m_list = df[df['question_no'] == i[1]]['answer_content'].tolist()
                    if len(m_list) > 0:
                        prop4 = len(str(m_list[0]).split(','))
                        sale_amt_v4 += amt4 * prop4
                sale_amt_v5 = 0 if get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome') == -9999 else get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
                jyxx_tax_return = 0 if get_answer(df, 'JYXX_TaxReturn') == -9999 else get_answer(df, 'JYXX_TaxReturn')
                jyxx_occupyratio = 0 if get_answer(df, 'JYXX_OccupyRatio') == -9999 or get_answer(df, 'JYXX_OccupyRatio') <= 0.000001 else get_answer(df, 'JYXX_OccupyRatio')
                sale_amt_v6 = jyxx_tax_return / jyxx_occupyratio \
                    if jyxx_occupyratio > 0 else 0
                jylr_lastyearvalue = 0 if get_answer(df, 'JYLR_LastYearValue') == -9999 else get_answer(df, 'JYLR_LastYearValue')
                jylr_netprofit = 0 if get_answer(df, 'JYLR_NetProfit') == -9999 or get_answer(df, 'JYLR_NetProfit') <= 0.000001 else get_answer(df, 'JYLR_NetProfit')
                sale_amt_v7 = jylr_lastyearvalue / jylr_netprofit \
                    if jylr_netprofit > 0 else 0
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
                    jyxx_export_rebate = 0 if get_answer(df, 'JXYX_EXPORT_REBATE') == -9999 else get_answer(df, 'JXYX_EXPORT_REBATE')
                    jyxx_custome_ratio = 0 if get_answer(df, 'JXYX_CUSTOME_RATIO') == -9999 or get_answer(df, 'JXYX_CUSTOME_RATIO') <= 0.000001 else get_answer(df, 'JXYX_CUSTOME_RATIO')
                    sale_amt_v8 = jyxx_export_rebate / jyxx_custome_ratio if jyxx_custome_ratio > 0 else 0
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
                flexible_cost = 0 if get_answer(df, 'XSEJCBXX_StockCost') == -9999 else get_answer(df, 'XSEJCBXX_StockCost')
            # 损益表-毛利润
            gross_profit = sale_amt - flexible_cost
            # 损益表-毛利润率
            gross_profit_ratio = gross_profit / sale_amt if sale_amt > 0 else 0
            # 损益表-营业固定成本
            fixed_temp1_zz = 0 if get_answer(df, 'XSEJCBXX_TotalExpenditureAmount') == -9999 else get_answer(df, 'XSEJCBXX_TotalExpenditureAmount')
            fixed_temp2_zz = 0 if get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost') == -9999 else get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost')
            fixed_cost = fixed_temp1_zz - flexible_cost - fixed_temp2_zz
            # 损益表-其他支出
            other_cost = 0 if get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost') == -9999 else get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost')
            # 损益表-其他收入
            other_income_temp1_zz = 0 if get_answer(df, 'GRZCFL_LDZCDWTZ_YearCheckShareAmount') == -9999 else get_answer(df, 'GRZCFL_LDZCDWTZ_YearCheckShareAmount')
            other_income_temp2_zz = 0 if get_answer(df, 'QYZCFL_LDZCDWTZ_YearCheckShareAmount') == -9999 else get_answer(df, 'QYZCFL_LDZCDWTZ_YearCheckShareAmount')
            other_income_temp3_zz = 0 if get_answer(df, 'JKR_GLXZ_SpouseCheckYearIncome') == -9999 else get_answer(df, 'JKR_GLXZ_SpouseCheckYearIncome')
            other_income = other_income_temp1_zz + other_income_temp2_zz + other_income_temp3_zz
            # 损益表-净利润
            net_profit_value = gross_profit - fixed_cost - other_cost + other_income
            # 损益表-净利润率
            net_profit_ratio = net_profit_value / sale_amt if sale_amt > 0 else 0
            self.variables['profitloss_sale_amt_zz'] = sale_amt
            self.variables['profitloss_net_profit_value_zz'] = net_profit_value
            self.variables['profitloss_net_profit_ratio_zz'] = net_profit_ratio

            # 规则1
            # 借款人和配偶的工商数据持股比例s%与问卷填写的实际持股比例y%存在较大差异


            # 规则2
            # 去年的每单位水电损耗产生的效益s万元与今年的每单位水电损耗产生的效益y万元存在较大差异
            elec_fee_temp1 = 0 if get_answer(df, 'XSEJCBXX_TOneYearSalesVolume') == -9999 else get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
            elec_fee_temp2 = 0 if get_answer(df, 'XSEJCBXX_WaterAndElecCost') == -9999 or get_answer(df, 'XSEJCBXX_WaterAndElecCost') <= 0.000001 else get_answer(df, 'XSEJCBXX_WaterAndElecCost')
            elec_fee_unit_T1_zz = elec_fee_temp1 / elec_fee_temp2 if elec_fee_temp2 > 0 else 0
            elec_fee_temp3 = 0 if get_answer(df, 'XSEJCBXX_ExpectTYearSalesVolume') == -9999 else get_answer(df, 'XSEJCBXX_ExpectTYearSalesVolume')
            elec_fee_temp4 = 0 if get_answer(df, 'XSEJCBXX_CurYearWaterAndElecCost') == -9999 or get_answer(df, 'XSEJCBXX_CurYearWaterAndElecCost') <= 0.000001 else get_answer(df, 'XSEJCBXX_CurYearWaterAndElecCost')
            elec_fee_unit_T0_zz = elec_fee_temp3 / elec_fee_temp4 if elec_fee_temp4 > 0 else 0
            result_002_zz = abs(elec_fee_unit_T0_zz / elec_fee_unit_T1_zz - 1) if elec_fee_unit_T1_zz > 0 else 0
            self.variables['elec_fee_unit_T1_zz'] = elec_fee_unit_T1_zz
            self.variables['elec_fee_unit_T0_zz'] = elec_fee_unit_T0_zz
            self.variables['result_002_zz'] = result_002_zz

            # 规则3
            # 盈亏平衡点s万元与去年营业支出总额y万元存在较大差异
            survey_bal_point_zz = 0 if get_answer(df, 'XSEJCBXX_HowMuchBreakEven') == -9999 or get_answer(df, 'XSEJCBXX_HowMuchBreakEven') <= 0.000001 else get_answer(df, 'XSEJCBXX_HowMuchBreakEven')
            survey_T1_cost_amt_zz = 0 if get_answer(df, 'XSEJCBXX_TotalExpenditureAmount') == -9999 else get_answer(df, 'XSEJCBXX_TotalExpenditureAmount')
            result_003_zz = abs(survey_T1_cost_amt_zz / survey_bal_point_zz - 1) if survey_bal_point_zz > 0 else 0
            self.variables['survey_bal_point_zz'] = survey_bal_point_zz
            self.variables['survey_T1_cost_amt_zz'] = survey_T1_cost_amt_zz
            self.variables['result_003_zz'] = result_003_zz

            # 规则4
            # 近一年流水经营性进账收入s万元与去年营业收入y万元存在较大差异
            income_statement_12m_zz = 0 if get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome') == -9999 else get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
            result_005_zz = abs(income_statement_12m_zz / sale_amt - 1) if sale_amt > 0 else 0
            self.variables['income_statement_12m_zz'] = income_statement_12m_zz
            self.variables['result_005_zz'] = result_005_zz

            # 规则5
            # 近一年流水经营性进账收入加应收账款折后总金额s万元与去年营业收入y万元存在较大差异
            income_statement_12m_zz = 0 if get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome') == -9999 else get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
            receivable_amt_zz = 0 if get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue') == -9999 or get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue') <= 0.000001 else get_answer(df, 'QYZCFL_JYXLDZCYSZK_PresentValue')
            income_receivable_amt_zz = income_statement_12m_zz + receivable_amt_zz
            result_006_zz = abs(income_receivable_amt_zz / sale_amt - 1) if sale_amt > 0 else 0
            self.variables['receivable_amt_zz'] = receivable_amt_zz
            self.variables['income_receivable_amt_zz'] = income_receivable_amt_zz
            self.variables['result_006_zz'] = result_006_zz

            # 规则6
            # 测算去年营业收入s万元与去年营业收入y万元存在较大差异
            result_007_zz = abs(max_sale_amt / sale_amt - 1) if sale_amt > 0 else 0
            self.variables['max_sale_amt_zz'] = max_sale_amt
            self.variables['result_007_zz'] = result_007_zz

            # 规则7
            # 根据单项业务类型占比推算的年营业额存在较大差异，最高年营业额s万元，最低年营业额y万元
            temp_list1_1 = df[(df['question_no'] == 'JYXX_BT_YearBusinessVolume') &
                              (df['answer_content'] != '')]['answer_content'].astype(float).to_list()
            temp_list1_2 = df[(df['question_no'] == 'JYXX_BT_BusinessVolumeProp') &
                              (df['answer_content'] != '')]['answer_content'].astype(float).to_list()
            temp_list1 = []
            if len(temp_list1_1) > 0:
                for i in range(len(temp_list1_1)):
                    sale_amt_temp1 = temp_list1_1[i] / temp_list1_2[i] if temp_list1_2[i] > 0 else 0
                    temp_list1.append(sale_amt_temp1)
                cal_t1_sale_amt_type_max_zz = max(temp_list1) if len(temp_list1) > 0 else 0
                cal_t1_sale_amt_type_min_zz = min(temp_list1) if len(temp_list1) > 0 else 0
                result_008_zz = (cal_t1_sale_amt_type_max_zz - cal_t1_sale_amt_type_min_zz) / cal_t1_sale_amt_type_max_zz \
                    if cal_t1_sale_amt_type_max_zz > 0 else 0
                self.variables['cal_T1_sale_amt_type_max_zz'] = cal_t1_sale_amt_type_max_zz
                self.variables['cal_T1_sale_amt_type_min_zz'] = cal_t1_sale_amt_type_min_zz
                self.variables['result_008_zz'] = result_008_zz

            # 规则8
            # 根据下游客户营业额占比推算的年营业额存在较大差异，最高年营业额s万元，最低年营业额y万元
            temp_list2_1 = df[(df['question_no'] == 'JYXX_LPC_YearBusinessVolume') &
                              (df['answer_content'] != '')]['answer_content'].astype(float).to_list()
            temp_list2_2 = df[(df['question_no'] == 'JYXX_LPC_BusinessVolumeProp') &
                              (df['answer_content'] != '')]['answer_content'].astype(float).to_list()
            temp_list2 = []
            if len(temp_list2_1) > 0:
                for i in range(len(temp_list2_1)):
                    sale_amt_temp2 = temp_list2_1[i] / temp_list2_2[i] if temp_list2_2[i] > 0 else 0
                    temp_list2.append(sale_amt_temp2)
                cal_t1_sale_amt_cus_max_zz = max(temp_list2) if len(temp_list2) > 0 else 0
                cal_t1_sale_amt_cus_min_zz = min(temp_list2) if len(temp_list2) > 0 else 0
                result_009_zz = (cal_t1_sale_amt_cus_max_zz - cal_t1_sale_amt_cus_min_zz) / cal_t1_sale_amt_cus_max_zz \
                    if cal_t1_sale_amt_cus_max_zz > 0 else 0
                self.variables['cal_t1_sale_amt_cus_max_zz'] = cal_t1_sale_amt_cus_max_zz
                self.variables['cal_t1_sale_amt_cus_min_zz'] = cal_t1_sale_amt_cus_min_zz
                self.variables['result_009_zz'] = result_009_zz

            # 规则9
            # 测算净利润s万元与去年净利润y万元存在较大差异
            net_profit_value_T1_zz = 0 if get_answer(df, 'JYLR_LastYearValue') == -9999 or get_answer(df, 'JYLR_LastYearValue') <= 0.000001 else get_answer(df, 'JYLR_LastYearValue')
            result_012_zz = abs(
                net_profit_value / net_profit_value_T1_zz - 1) if net_profit_value_T1_zz > 0 else 0
            self.variables['net_profit_value_T1_zz'] = net_profit_value_T1_zz
            self.variables['result_012_zz'] = result_012_zz

            # 规则10
            # 测算的净利润率s%超出行业常规水平，请再次确认并视实际情况做出披露
            self.variables['result_013_zz'] = net_profit_ratio

            # 规则11
            # 测算净利润率s%跟净利润率y%存在较大差异
            survey_net_profit_ratio_zz = 0 if get_answer(df, 'JYLR_NetProfit') == -9999 else get_answer(df, 'JYLR_NetProfit')
            result_014_zz = abs(net_profit_ratio - survey_net_profit_ratio_zz)
            self.variables['survey_net_profit_ratio_zz'] = survey_net_profit_ratio_zz
            self.variables['result_014_zz'] = result_014_zz

            # 规则12
            # 今年净利润率s%跟净利润率y%存在较大差异，请关注成本变化
            profit_end_month = datetime.strptime(self.loan_create_date, '%Y-%m-%d').month
            cal_T0_net_temp1_zz = 0 if get_answer(df, 'JYLR_NPC_NetProfit') == -9999 else get_answer(df, 'JYLR_NPC_NetProfit')
            cal_T0_net_temp2_zz = 0 if get_answer(df, 'XSEJCBXX_TYearSalesVolume') == -9999 or get_answer(df, 'XSEJCBXX_TYearSalesVolume') <= 0.000001 else get_answer(df, 'XSEJCBXX_TYearSalesVolume')
            cal_T0_net_profit_ratio_zz = cal_T0_net_temp1_zz / cal_T0_net_temp2_zz if cal_T0_net_temp2_zz > 0 else 0
            if profit_end_month > 6:
                result_016_zz = abs(cal_T0_net_profit_ratio_zz - survey_net_profit_ratio_zz)
            else:
                result_016_zz = 0
            self.variables['cal_T0_net_profit_ratio_zz'] = cal_T0_net_profit_ratio_zz
            self.variables['result_016_zz'] = result_016_zz

            # 规则13
            # 成本占比s%与客户材料佐证成本占比y%存在较大差异
            cal_profit2cost_ratio_zz = 1 - net_profit_value_T1_zz / sale_amt if sale_amt > 0 else 0
            total_expense_amt_zz = 0 if get_answer(df, 'XSEJCBXX_TotalExpenditureAmount') == -9999 else get_answer(df, 'XSEJCBXX_TotalExpenditureAmount')
            cal_T1_cost_ratio_zz = total_expense_amt_zz / sale_amt if sale_amt > 0 else 0
            result_017_zz = abs(cal_profit2cost_ratio_zz - cal_T1_cost_ratio_zz) if cal_profit2cost_ratio_zz != 0 else 0
            self.variables['cal_profit2cost_ratio_zz'] = cal_profit2cost_ratio_zz
            self.variables['cal_T1_cost_ratio_zz'] = cal_T1_cost_ratio_zz
            self.variables['result_017_zz'] = result_017_zz

            # 规则14
            # 应收账款对象较集中
            temp_list3 = df[(df['question_no'] == 'QYZCFL_JYXLDZCYSZK_PresentValue') &
                            (df['answer_content'] != '')]['answer_content'].astype(float).to_list()
            if len(temp_list3) > 0:
                if len(temp_list3) > 1:
                    first_receivable_amt_zz = sorted(temp_list3)[-1]
                    second_receivable_amt_zz = sorted(temp_list3)[-2]
                else:
                    first_receivable_amt_zz = sorted(temp_list3)[-1]
                    second_receivable_amt_zz = 0
                # result_015_1_zz = first_receivable_amt_zz / receivable_amt_zz if receivable_amt_zz > 0 or first_receivable_amt_zz != -9999.0 else -9999.0
                # result_015_2_zz = (first_receivable_amt_zz + second_receivable_amt_zz) / receivable_amt_zz if receivable_amt_zz > 0 or first_receivable_amt_zz != -9999 or second_receivable_amt_zz != -9999 else -9999.0
                result_015_1_zz = first_receivable_amt_zz / receivable_amt_zz \
                    if receivable_amt_zz > 0 and first_receivable_amt_zz != -9999 else -9999.0
                receivable_amt_zz_top2 = 0
                if first_receivable_amt_zz != -9999:
                    receivable_amt_zz_top2 += first_receivable_amt_zz
                if second_receivable_amt_zz != -9999:
                    receivable_amt_zz_top2 += second_receivable_amt_zz
                result_015_2_zz = receivable_amt_zz_top2 / receivable_amt_zz \
                    if receivable_amt_zz > 0 and receivable_amt_zz_top2 != 0 else -9999.0
                self.variables['first_receivable_amt_zz'] = first_receivable_amt_zz
                self.variables['second_receivable_amt_zz'] = second_receivable_amt_zz
                self.variables['result_015_1_zz'] = result_015_1_zz
                self.variables['result_015_2_zz'] = result_015_2_zz

            # 规则15
            # 账龄1年以上的应收账款占比较高
            temp_df = df[df['question_no'].isin(['QYZCFL_JYXLDZCYSZK_PresentValue', 'QYZCFL_JYXLDZCYSZK_AccountAge'])]
            if temp_df.shape[0] > 0:
                data = unstack_df(temp_df, 'question_no', 'answer_content', 'row_num')
                receivable_amt_12m_zz = data[data['QYZCFL_JYXLDZCYSZK_AccountAge'].astype(int) > 12][
                    'QYZCFL_JYXLDZCYSZK_PresentValue'].astype(float).sum()
                result_019_zz = receivable_amt_12m_zz / receivable_amt_zz if receivable_amt_zz > 0 else -9999.0
                self.variables['receivable_amt_12m_zz'] = receivable_amt_12m_zz
                self.variables['result_019_zz'] = result_019_zz

            # 规则16
            # 采购成本存在较大差异
            raw_cost_T1_amt_zz = 0 if get_answer(df, 'JYXX_IP_YearBuyAmount') == -9999 else get_answer(df, 'JYXX_IP_YearBuyAmount')
            survey_raw_cost_amt_zz = 0 if get_answer(df, 'XSEJCBXX_StockCost') == -9999 else get_answer(df, 'XSEJCBXX_StockCost')
            result_020_zz = abs(raw_cost_T1_amt_zz / sale_amt - survey_raw_cost_amt_zz / sale_amt) if sale_amt > 0 else 0
            self.variables['raw_cost_T1_amt_zz'] = raw_cost_T1_amt_zz
            self.variables['survey_raw_cost_amt_zz'] = survey_raw_cost_amt_zz
            self.variables['result_020_zz'] = result_020_zz

            # 规则17
            # 上游采购商与流水上游Top10重合度为x
            survey_expense_lst = df[(df['question_no'] == 'JYXX_IP_PartnerName') &
                                    (df['answer_content'] != '')]['answer_content'].to_list()
            lite_expense_lst = lite_df['expense'].to_list()
            self.variables['result_021_zz_temp1'] = lite_expense_lst
            self.variables['result_021_zz_temp2'] = survey_expense_lst
            if len(survey_expense_lst) > 0 and len(lite_expense_lst) > 0:
                result_021_zz = 0
                for i in survey_expense_lst:
                    if i in lite_expense_lst:
                        result_021_zz += 1
                self.variables['result_021_zz'] = result_021_zz
            else:
                self.variables['result_021_zz'] = 0

            # 规则18
            # 下游与流水下游交易对手存在较大差异
            survey_income_lst = df[(df['question_no'] == 'JYXX_LPC_Name') &
                                   (df['answer_content'] != '')]['answer_content'].to_list()
            lite_income_lst = lite_df['income'].to_list()
            self.variables['result_022_zz_temp1'] = lite_income_lst
            self.variables['result_022_zz_temp2'] = survey_income_lst
            if len(survey_income_lst) > 0 and len(lite_income_lst) > 0:
                result_022_zz = 0
                for i in survey_income_lst:
                    if i in lite_income_lst:
                        result_022_zz += 1
                self.variables['result_022_zz'] = result_022_zz
            else:
                self.variables['result_022_zz'] = 0

            # 规则19
            # 测算出口营业额s万元与去年出口营业额y万元存在较大差异
            channel_name_lst = df[(df['question_no'] == 'JXYX_SALE_CHANNELName') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            export_rebate = 0 if get_answer(df, 'JXYX_EXPORT_REBATE') == - 9999 else get_answer(df, 'JXYX_EXPORT_REBATE')
            custom_ratio = 0 if get_answer(df, 'JXYX_CUSTOME_RATIO') == - 9999 or get_answer(df, 'JXYX_CUSTOME_RATIO') <= 0.000001 else get_answer(df, 'JXYX_CUSTOME_RATIO')
            if ('其他' in channel_name_lst or '间接出口' in channel_name_lst) and len(channel_name_lst) > 0:
                cal_export_amt_zz = -9999
                survey_export_amt_zz = -9999
                result_023_zz = -9999
            else:
                cal_export_amt_zz = export_rebate / custom_ratio if custom_ratio > 0 else 0
                survey_export_amt_zz = 0 if get_answer(df, 'JXYX_SALE_YearBusinessVolume') == -9999 or get_answer(df, 'JXYX_SALE_YearBusinessVolume') <= 0.000001 else get_answer(df, 'JXYX_SALE_YearBusinessVolume')
                result_023_zz = abs(cal_export_amt_zz / survey_export_amt_zz - 1) if survey_export_amt_zz > 0 else 0
            self.variables['cal_export_amt_zz'] = cal_export_amt_zz
            self.variables['survey_export_amt_zz'] = survey_export_amt_zz
            self.variables['result_023_zz'] = result_023_zz

    # 小通用交叉检验变量加工
    def cross_xty(self):
        df = self._basic_df()
        dic_df = self._dic_df()
        industry = dic_df['template_no'].to_list()[0]
        sale_amt = 0
        max_sale_amt = 0
        flexible_cost = 0
        if df is not None and df.shape[0] > 0:
            if industry == 'X_UNIVERSAL':
                # 损益表-营业额
                sale_amt_v1 = 0 if get_answer(df, 'XSEJCBXX_TOneYearSalesVolume') == -9999 else get_answer(df, 'XSEJCBXX_TOneYearSalesVolume')
                sale_amt_v2 = 0 if get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome') == -9999 else get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
                temp1_value = 0 if get_answer(df, 'JYLR_LastYearValue') == -9999 else get_answer(df, 'JYLR_LastYearValue')
                temp2_value = 0 if get_answer(df, 'JYLR_NetProfit') == -9999 or get_answer(df, 'JYLR_NetProfit') <= 0.000001 else get_answer(df, 'JYLR_NetProfit')
                sale_amt_v3 = temp1_value / temp2_value if temp2_value > 0 else 0
                max_sale_amt = max(sale_amt_v1, sale_amt_v2, sale_amt_v3)
                sale_cnt = 0
                sale_amt = 0
                for x in [sale_amt_v1, sale_amt_v2, sale_amt_v3]:
                    if x > 0:
                        sale_cnt += 1
                        sale_amt += x
                sale_amt /= sale_cnt if sale_cnt > 0 else 1
                # 损益表-营业可变成本
                flexible_cost = 0 if get_answer(df, 'XSEJCBXX_StockCost') == -9999 else get_answer(df, 'XSEJCBXX_StockCost')
            # 损益表-毛利润
            gross_profit = sale_amt - flexible_cost
            # 损益表-毛利润率
            gross_profit_ratio = gross_profit / sale_amt if sale_amt > 0 else 0
            # 损益表-营业固定成本
            fixed_temp1_xty = 0 if get_answer(df, 'XSEJCBXX_TotalExpenditureAmount') == -9999 else get_answer(df, 'XSEJCBXX_TotalExpenditureAmount')
            fixed_temp2_xty = 0 if get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost') == -9999 else get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost')
            fixed_cost = fixed_temp1_xty - flexible_cost - fixed_temp2_xty
            # 损益表-其他支出
            other_cost = 0 if get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost') == -9999 else get_answer(df, 'XSEJCBXX_OtherOperateOrFamilyCost')
            # 损益表-其他收入
            other_income_temp1 = 0 if get_answer(df, 'GRZCFL_LDZCDWTZ_YearCheckShareAmount') == -9999 else get_answer(df, 'GRZCFL_LDZCDWTZ_YearCheckShareAmount')
            other_income_temp2 = 0 if get_answer(df, 'QYZCFL_LDZCDWTZ_YearCheckShareAmount') == -9999 else get_answer(df,'QYZCFL_LDZCDWTZ_YearCheckShareAmount')
            other_income_temp3 = 0 if get_answer(df, 'JKR_GLXZ_SpouseCheckYearIncome') == -9999 else get_answer(df,'JKR_GLXZ_SpouseCheckYearIncome')
            other_income = other_income_temp1 + other_income_temp2 + other_income_temp3
            # 损益表-净利润
            net_profit_value = gross_profit - fixed_cost - other_cost + other_income
            # 损益表-净利润率
            net_profit_ratio = net_profit_value / sale_amt if sale_amt > 0 else 0
            self.variables['profitloss_sale_amt_xty'] = sale_amt
            self.variables['profitloss_net_profit_value_xty'] = net_profit_value
            self.variables['profitloss_net_profit_ratio_xty'] = net_profit_ratio

            # 规则1
            # 借款人和配偶的工商数据持股比例s%与问卷填写的实际持股比例y%存在较大差异

            # 规则2
            # 近一年流水经营性进账收入s万元与去年销售收入y万元存在较大差异
            income_statement_12m_xty = 0 if get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome') == -9999 else get_answer(df, 'JKR_KJXLSXX_YearOperatingIncome')
            result_003_xty = abs(income_statement_12m_xty / sale_amt - 1) if sale_amt > 0 else -9999.0
            self.variables['income_statement_12m_xty'] = income_statement_12m_xty
            self.variables['result_003_xty'] = result_003_xty

            # 规则3
            # 测算去年销售收入s万元与去年销售收入y万元存在较大差异
            result_005_xty = abs(max_sale_amt / sale_amt - 1) if sale_amt > 0 else -9999.0
            self.variables['max_sale_amt_xty'] = max_sale_amt
            self.variables['result_005_xty'] = result_005_xty

            # 规则4
            # 测算净利润s万元与去年净利润y万元存在较大差异
            net_profit_value_T1_xty = 0 if get_answer(df, 'JYLR_LastYearValue') == -9999 or get_answer(df, 'JYLR_LastYearValue') <= 0.000001 else get_answer(df, 'JYLR_LastYearValue')
            result_008_xty = abs(net_profit_value / net_profit_value_T1_xty - 1) if net_profit_value_T1_xty > 0 else -9999.0
            self.variables['net_profit_value_T1_xty'] = net_profit_value_T1_xty
            self.variables['result_008_xty'] = result_008_xty

            # 规则5
            # 测算的净利润率s%超出行业常规水平，请再次确认并视实际情况做出披露
            self.variables['result_009_xty'] = net_profit_ratio

            # 规则6
            # 测算净利润率s%跟净利润率y%存在较大差异
            survey_net_profit_ratio_xty = 0 if get_answer(df, 'JYLR_NetProfit') == -9999 else get_answer(df, 'JYLR_NetProfit')
            result_010_xty = abs(net_profit_ratio - survey_net_profit_ratio_xty)
            self.variables['survey_net_profit_ratio_xty'] = survey_net_profit_ratio_xty
            self.variables['result_010_xty'] = result_010_xty

            # 规则7
            # 今年净利润率s%跟净利润率y%存在较大差异，请关注成本变化
            profit_end_month = datetime.strptime(self.loan_create_date, '%Y-%m-%d').month
            cal_T0_net_profit_ratio_xty1 = 0 if get_answer(df, 'JYLR_NPC_NetProfit') == -9999 else get_answer(df, 'JYLR_NPC_NetProfit')
            cal_T0_net_profit_ratio_xty2 = 0 if get_answer(df, 'XSEJCBXX_TYearSalesVolume') == -9999 or get_answer(df, 'XSEJCBXX_TYearSalesVolume') <= 0.000001 else get_answer(df, 'XSEJCBXX_TYearSalesVolume')
            cal_T0_net_profit_ratio_xty = cal_T0_net_profit_ratio_xty1 / cal_T0_net_profit_ratio_xty2 \
                if cal_T0_net_profit_ratio_xty2 > 0 else 0
            if profit_end_month > 6:
                result_012_xty = abs(cal_T0_net_profit_ratio_xty - survey_net_profit_ratio_xty)
            else:
                result_012_xty = 0
            self.variables['cal_T0_net_profit_ratio_xty'] = cal_T0_net_profit_ratio_xty
            self.variables['result_012_xty'] = result_012_xty

            # 规则8
            # 成本占比s%与客户材料佐证成本占比y%存在较大差异
            cal_profit2cost_ratio_xty = 1 - net_profit_value_T1_xty / sale_amt if sale_amt > 0 else 0
            total_expense_amt_xty = 0 if get_answer(df, 'XSEJCBXX_TotalExpenditureAmount') == -9999 else get_answer(df, 'XSEJCBXX_TotalExpenditureAmount')
            cal_T1_cost_ratio_xty = total_expense_amt_xty / sale_amt if sale_amt > 0 else 0
            result_013_xty = abs(cal_profit2cost_ratio_xty - cal_T1_cost_ratio_xty)
            self.variables['cal_profit2cost_ratio_xty'] = cal_profit2cost_ratio_xty
            self.variables['cal_T1_cost_ratio_xty'] = cal_T1_cost_ratio_xty
            self.variables['result_013_xty'] = result_013_xty

    # 判断是否有流水解析文件
    # def check_has_file(self):
    #     df = self.df.copy()
    #     # 业务申请流水号
    #     opera_no = self.full_msg.get('strategyParam').get('operaNo')

        # 判断是否有流水文件
        # sql_trans = '''
        #        select b.file_name
        #        from cus_rel_account a
        #        left JOIN trans_file_info b on a.id = b.cus_rel_account_id
        #        where a.out_apply_no = %(opera_no)s
        #        and b.file_name is not NULL
        #    '''
        # df_trans = sql_to_df(sql=sql_trans, params={"opera_no": opera_no})
        # if df_trans.empty:
        #     self.variables['trans_file_not_fund'] = 1

    def transform(self):
        self.df = self._basic_df()
        self.dic_df = self._dic_df()
        self.lite_df = self._lite_counterparty()
        self.choice_industry()
        # self.check_has_file()
