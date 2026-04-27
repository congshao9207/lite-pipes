from mapping.tranformer import Transformer
from util.mysql_reader import sql_to_df
import pandas as pd
import re


def get_answer(df, question_no):
    temp_df = df[(df['question_no'] == question_no) & (df['answer_content'] != '')]
    res = -9999.0
    if temp_df.shape[0] > 0:
        res = temp_df['answer_content'].apply(
            lambda x: float(x) if pd.notna(x) and re.search(r'\d+\.?\d*', x) else 0).sum()
    return res


class T00004(Transformer):
    def __init__(self):
        super().__init__()
        self.df = None
        self.dic_df = None
        self.variables = {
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
            'accounts_payable_sum_gc': -9999.0, 'accounts_payable_total_gc': -9999.0, 'income_rate_my': -9999.0,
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
            'accounts_payable_total_my': -9999.0, 'income_rate_last_year_in_total_fw': -9999.0,
            'income_rate_last_year_fw': -9999.0, 'income_rate_per_per': -9999.0, 'income_rate_coll_per_fw': -9999.0,
            'income_rate_coll_per_fw_diff': -9999.0, 'income_rate_max1_coll_div_fw': -9999.0,
            'income_rate_min1_coll_div_fw': -9999.0, 'income_rate_coll_div_diff_fw': -9999.0,
            'income_rate_sum_fw': -9999.0, 'income_rate_max_fw': -9999.0,
            'income_rate_min_fw': -9999.0, 'income_diff_rate_fw': -9999.0, 'all_cost_monthly_fw': -9999.0,
            'cost_monthly_in_total_fw': -9999.0, 'all_cost_monthly_diff_fw': -9999.0,
            'net_profit_last_year_fw': -9999.0, 'net_profit_without_all_cost_fw': -9999.0,
            'net_profit_last_year_diff_fw': -9999.0, 'account_statement_sum_fw': -9999.0,
            'account_statement_diff_fw': -9999.0, 'net_profit_per_last_year_fw': -9999.0,
            'net_profit_per_calculate_last_year_fw': -9999.0, 'net_profit_per_diff_fw': -9999.0,
            'net_profit_per_calculate_yb_last_year_fw': -9999.0, 'net_profit_per_diff_yb_fw': -9999.0,
            'net_profit_last_year_calculate_fw': -9999.0, 'net_profit_last_year_diff_1_fw': -9999.0,
            'net_profit_yb_last_year_calculate_fw': -9999.0, 'net_profit_yb_last_year_diff_fw': -9999.0,
            'debt_receivable_total_fw': -9999.0, 'debt_receivable_detail_fw': -9999.0, 'debt_payable_total_fw': -9999.0,
            'debt_payable_detail_fw': -9999.0, 'income_rate_mode_per_sc': -9999.0,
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
            'debt_payable_total_sc': -9999.0, 'debt_payable_detail_sc': -9999.0, 'credit_file_not_fund_main': 0,
            'credit_file_not_fund_guar': 0,
            'credit_file_not_fund_guar_name': "",
            'trans_file_not_fund': 0
        }

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _dic_df(self):
        sql = """select * from iqp_survey_subject where survey_no = %(survey_no)s"""
        dic_df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return dic_df

    def choice_industry(self):
        # T_TRADE
        # 贸易行业
        # T_SERVICE
        # 服务行业
        # T_MANUFACTURE
        # 制造行业
        # T_INDUSTRY
        # 工程行业
        dic_df = self.dic_df.copy()
        if len(dic_df) > 0:
            self.variables['template_no'] = dic_df['template_no'][0]
        if 'T_TRADE' in dic_df['template_no'].to_list():
            self.cross_my()
        elif 'T_INDUSTRY' in dic_df['template_no'].to_list():
            self.cross_gc()
        elif 'T_SERVICE' in dic_df['template_no'].to_list():
            self.cross_fw()
        elif 'T_MANUFACTURE' in dic_df['template_no'].to_list():
            self.cross_sc()

    # 工程交叉检验变量加工
    def cross_gc(self):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            # 规则1
            # 工程类型产值占比
            income_rate_gc = get_answer(df, 'JYXX_PT_ProjectValueProportion')
            self.variables['income_rate_gc'] = income_rate_gc
            # 规则2
            # 多项营业额最大值，多项营业额差异最大比例
            temp_list = []
            temp_list1 = df[(df['question_no'] == 'JYXX_PT_ProjectYearValue') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            temp_list2 = df[(df['question_no'] == 'JYXX_PT_ProjectValueProportion') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            if len(temp_list1) == 0:
                business_amt_max_gc = -9999.0
                business_amt_min_gc = -9999.0
                business_diff_rate_gc = -9999.0
            else:
                for i in range(len(temp_list1)):
                    if float(temp_list2[i]) != 0:
                        temp_value = float(temp_list1[i]) / float(temp_list2[i])
                        temp_list.append(temp_value)
                business_amt_max_gc = max(temp_list)
                business_amt_min_gc = min(temp_list)
                if business_amt_max_gc != 0:
                    business_diff_rate_gc = abs(1 - business_amt_min_gc / business_amt_max_gc)
                else:
                    business_diff_rate_gc = -9999.0
            self.variables[
                'business_amt_max_gc'] = business_amt_max_gc / 10000 if business_amt_max_gc != -9999 else -9999.0
            self.variables[
                'business_amt_min_gc'] = business_amt_min_gc / 10000 if business_amt_min_gc != -9999 else -9999.0
            self.variables['business_diff_rate_gc'] = business_diff_rate_gc
            # 规则3
            # 近一年流水的经营性进账与去年营业额数据差异绝对值
            account_statement_sum_gc = get_answer(df, 'LSJZXXX_Income')
            last_year_value_gc = get_answer(df, 'NGCLXX_LastYearSale')
            if account_statement_sum_gc == -9999 or last_year_value_gc in [-9999, 0]:
                account_statement_diff_gc = -9999.0
            else:
                account_statement_diff_gc = abs(1 - account_statement_sum_gc / last_year_value_gc)
            self.variables[
                'account_statement_sum_gc'] = account_statement_sum_gc / 10000 if account_statement_sum_gc != -9999 else -9999.0
            self.variables[
                'last_year_value_gc'] = last_year_value_gc / 10000 if last_year_value_gc != -9999 else -9999.0
            self.variables['account_statement_diff_gc'] = account_statement_diff_gc
            # 规则4
            # 工程类型合计营业额与去年营业额
            indu_type_total_gc = get_answer(df, 'JYXX_PT_ProjectYearValue')
            last_year_value_gc = get_answer(df, 'NGCLXX_LastYearSale')
            if indu_type_total_gc == -9999 or last_year_value_gc in [-9999, 0]:
                indu_total_last_year_diff_gc = -9999.0
            else:
                indu_total_last_year_diff_gc = abs(1 - indu_type_total_gc / last_year_value_gc)
            self.variables[
                'indu_type_total_gc'] = indu_type_total_gc / 10000 if indu_type_total_gc != -9999 else -9999.0
            self.variables[
                'last_year_value_gc'] = last_year_value_gc / 10000 if last_year_value_gc != -9999 else -9999.0
            self.variables['indu_total_last_year_diff_gc'] = indu_total_last_year_diff_gc
            # 规则5
            # 去年净利润\去年总工程量-净利润率的绝对值
            temp_value1 = get_answer(df, 'JYLR_LastYearValue')
            temp_value2 = get_answer(df, 'NGCLXX_LastYearSale')
            if temp_value1 == -9999 or temp_value2 in [-9999, 0]:
                last_year_profit_rate_gc = -9999.0
            else:
                last_year_profit_rate_gc = temp_value1 / temp_value2
            overall_profit_rate_gc = get_answer(df, 'JYLR_NetProfit')
            if overall_profit_rate_gc == -9999 or last_year_profit_rate_gc == -9999:
                gap_last_year_overall_profit_gc = -9999.0
            else:
                gap_last_year_overall_profit_gc = abs(last_year_profit_rate_gc - overall_profit_rate_gc)
            self.variables['last_year_profit_rate_gc'] = last_year_profit_rate_gc
            self.variables['overall_profit_rate_gc'] = overall_profit_rate_gc
            self.variables['gap_last_year_overall_profit_gc'] = gap_last_year_overall_profit_gc
            # 规则6
            # 前年净利润\前年总工程量 - 净利润率的绝对值
            temp_value1 = get_answer(df, 'JYLR_BeforeYearValue')
            temp_value2 = get_answer(df, 'NGCLXX_BeforeLastYearSale')
            if temp_value1 == -9999 or temp_value2 in [-9999, 0]:
                prior_year_profit_rate_gc = -9999.0
            else:
                prior_year_profit_rate_gc = temp_value1 / temp_value2
            overall_profit_rate_gc = get_answer(df, 'JYLR_NetProfit')
            if prior_year_profit_rate_gc == -9999 or overall_profit_rate_gc == -9999:
                gap_prior_year_overall_profit_gc = -9999.0
            else:
                gap_prior_year_overall_profit_gc = abs(prior_year_profit_rate_gc - overall_profit_rate_gc)
            self.variables['prior_year_profit_rate_gc'] = prior_year_profit_rate_gc
            self.variables['overall_profit_rate_gc'] = overall_profit_rate_gc
            self.variables['gap_prior_year_overall_profit_gc'] = gap_prior_year_overall_profit_gc
            # 规则7
            # 去年一整年的营业额 * 净利润率与去年净利润比
            temp_value1 = get_answer(df, 'NGCLXX_LastYearSale')
            temp_value2 = get_answer(df, 'JYLR_NetProfit')
            if temp_value1 == -9999 or temp_value2 == -9999:
                last_year_pred_net_profit_gc = -9999.0
            else:
                last_year_pred_net_profit_gc = temp_value1 * temp_value2
            last_year_net_profit_gc = get_answer(df, 'JYLR_LastYearValue')
            if last_year_pred_net_profit_gc == -9999 or last_year_net_profit_gc in [-9999, 0]:
                diff_last_year_net_profit_gc = -9999.0
            else:
                diff_last_year_net_profit_gc = abs(1 - last_year_pred_net_profit_gc / last_year_net_profit_gc)
            self.variables[
                'last_year_pred_net_profit_gc'] = last_year_pred_net_profit_gc / 10000 if last_year_pred_net_profit_gc != -9999 else -9999.0
            self.variables[
                'last_year_net_profit_gc'] = last_year_net_profit_gc / 10000 if last_year_net_profit_gc != -9999 else -9999.0
            self.variables['diff_last_year_net_profit_gc'] = diff_last_year_net_profit_gc
            # 规则8
            # 前年一整年的营业额 * 净利润率与前年净利润比
            temp_value1 = get_answer(df, 'NGCLXX_BeforeLastYearSale')
            temp_value2 = get_answer(df, 'JYLR_NetProfit')
            if temp_value1 == -9999 or temp_value2 == -9999:
                prior_year_pred_net_profit_gc = -9999.0
            else:
                prior_year_pred_net_profit_gc = temp_value1 * temp_value2
            prior_year_net_profit_gc = get_answer(df, 'JYLR_BeforeYearValue')
            if prior_year_pred_net_profit_gc == -9999 or prior_year_net_profit_gc in [-9999, 0]:
                diff_prior_year_net_profit_gc = -9999.0
            else:
                diff_prior_year_net_profit_gc = abs(1 - prior_year_pred_net_profit_gc / prior_year_net_profit_gc)
            self.variables[
                'prior_year_pred_net_profit_gc'] = prior_year_pred_net_profit_gc / 10000 if prior_year_pred_net_profit_gc != -9999 else -9999.0
            self.variables[
                'prior_year_net_profit_gc'] = prior_year_net_profit_gc / 10000 if prior_year_net_profit_gc != -9999 else -9999.0
            self.variables['diff_prior_year_net_profit_gc'] = diff_prior_year_net_profit_gc
            # 规则9
            # 应收账款明细金额汇总应该小于等于应收账款总额
            total_receive_gc = get_answer(df, 'ZCXX_AccountsReceivable')
            sum_receive_gc = get_answer(df, 'ZCXX_AR_Summary')
            if total_receive_gc == -9999:
                total_receive_gc = 0
            if sum_receive_gc == -9999:
                sum_receive_gc = 0
            self.variables['total_receive_gc'] = total_receive_gc / 10000
            self.variables['sum_receive_gc'] = sum_receive_gc / 10000
            # 规则10
            # 同项目名称的应收账款与问题6（目前完成产值 - 已收款产值）上下差异
            temp_list = df[(df['question_no'] == 'ZCXX_AR_ProjectName') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            temp_list1 = df[(df['question_no'] == 'ZCXX_AR_Money') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            temp_dic = dict(zip(temp_list, temp_list1))
            temp_list = df[(df['question_no'] == 'JYXX_PN_ProjectName') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            temp_list1 = df[(df['question_no'] == 'JYXX_PN_ProjectCompleteValue') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            temp_list2 = df[(df['question_no'] == 'JYXX_PN_ProjectPastPaid') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            temp_dic1 = dict(zip(temp_list, zip(temp_list1, temp_list2)))
            temp_value = 0
            temp_index = 0
            if len(temp_dic) == 0 or len(temp_dic1) == 0:
                max_receive_1_gc = -9999.0
                max_receive_2_gc = -9999.0
                max_diff_receive_gc = -9999.0
            else:
                for i in temp_dic.keys():
                    if i in temp_dic1.keys() and float(temp_dic[i]) != 0:
                        if temp_value < abs(1 - (float(temp_dic1[i][0]) - float(temp_dic1[i][1])) / float(temp_dic[i])):
                            temp_value = abs(1 - (float(temp_dic1[i][0]) - float(temp_dic1[i][1])) / float(temp_dic[i]))
                            temp_index = i
                if temp_value == 0 and temp_index == 0:
                    max_receive_1_gc = -9999.0
                    max_receive_2_gc = -9999.0
                    max_diff_receive_gc = -9999.0
                else:
                    max_receive_1_gc = float(temp_dic[temp_index])
                    max_receive_2_gc = float(temp_dic1[temp_index][0]) - float(temp_dic1[temp_index][1])
                    if max_receive_2_gc == -9999 or max_receive_1_gc in [-9999, 0]:
                        max_diff_receive_gc = -9999.0
                    else:
                        max_diff_receive_gc = abs(1 - max_receive_2_gc / max_receive_1_gc)
            self.variables['max_receive_1_gc'] = max_receive_1_gc / 10000 if max_receive_1_gc != -9999 else -9999.0
            self.variables['max_receive_2_gc'] = max_receive_2_gc / 10000 if max_receive_2_gc != -9999 else -9999.0
            self.variables['max_diff_receive_gc'] = max_diff_receive_gc
            # 规则11
            # 净利润率大于毛利润率
            profit_margin_gc = get_answer(df, 'JYLR_NetProfit')
            gross_profit_margin_gc = get_answer(df, 'JYLR_GrossProfit')
            self.variables['profit_margin_gc'] = profit_margin_gc
            self.variables['gross_profit_margin_gc'] = gross_profit_margin_gc
            # 规则12
            # 应付账款明细汇总
            # 应付账款总额
            accounts_payable_sum_gc = get_answer(df, 'FZXX_AccountsMoney')
            accounts_payable_total_gc = get_answer(df, 'FZXX_AccountsPayable')
            if accounts_payable_sum_gc == -9999:
                accounts_payable_sum_gc = 0
            if accounts_payable_total_gc == -9999:
                accounts_payable_total_gc = 0
            self.variables['accounts_payable_sum_gc'] = accounts_payable_sum_gc / 10000
            self.variables['accounts_payable_total_gc'] = accounts_payable_total_gc / 10000

    # 贸易交叉检验变量加工
    def cross_my(self):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            # 规则13
            # 营业额占比总和 - 销售模式
            income_rate_my = get_answer(df, 'JYXX_MSMC_BusinessVolumeProp')
            self.variables['income_rate_my'] = income_rate_my
            # 规则14
            # 营业额占比总和 - 大客户
            income_rate_g_my = get_answer(df, 'JYXX_IDC_BusinessVolumeProp')
            self.variables['income_rate_g_my'] = income_rate_g_my
            # 规则15
            # 营业额合计 - 销售模式
            # 营业额合计 - 大客户
            # 营业额合计 - 淡旺季
            # 去年营业额
            income_t_sum_my = get_answer(df, 'JYXX_MSMC_YearBusinessVolume')
            income_g_sum_my = get_answer(df, 'JYXX_IDC_YearBusinessVolume')
            income_d_sum_my = 0
            if '是' in df[df['question_no'] == 'JYDWJ_IsLowBusySeason']['answer_content'].to_list():
                for m in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'],
                          ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt3 = get_answer(df, m[0])
                    m_list = df[df['question_no'] == m[1]]['answer_content'].tolist()
                    if len(m_list) > 0 and amt3 != -9999:
                        prop3 = str(m_list[0]).count('月')
                        income_d_sum_my += amt3 * prop3
            else:
                income_d_sum_my = -9999.0
            income_last_year_my = get_answer(df, 'JYYYEJCBXX_LastYearSale')
            income_max_sum_my = max([income_t_sum_my, income_g_sum_my, income_d_sum_my])
            self.variables['income_max_sum_my'] = income_max_sum_my / 10000 if income_max_sum_my != -9999 else -9999.0
            self.variables[
                'income_last_year_my'] = income_last_year_my / 10000 if income_last_year_my != -9999 else -9999.0
            # 规则16
            # 加权年营业额最大值
            # 加权年营业额最小值
            # 加权年营业额浮动比例绝对值
            temp_list = []
            temp_value1 = get_answer(df, 'JYXX_MSMC_YearBusinessVolume')
            temp_value2 = get_answer(df, 'JYXX_MSMC_BusinessVolumeProp')
            if temp_value1 == -9999 or temp_value2 in [-9999, 0]:
                pass
            else:
                temp_value = get_answer(df, 'JYXX_MSMC_YearBusinessVolume') / get_answer(df,
                                                                                         'JYXX_MSMC_BusinessVolumeProp')
                temp_list.append(temp_value)
            temp_value1 = get_answer(df, 'JYXX_IDC_YearBusinessVolume')
            temp_value2 = get_answer(df, 'JYXX_IDC_BusinessVolumeProp')
            if temp_value1 == -9999 or temp_value2 in [-9999, 0]:
                pass
            else:
                temp_value = get_answer(df, 'JYXX_IDC_YearBusinessVolume') / get_answer(df,
                                                                                        'JYXX_IDC_BusinessVolumeProp')
                temp_list.append(temp_value)
            if '是' in df[df['question_no'] == 'JYDWJ_IsLowBusySeason']['answer_content'].to_list():
                temp_list.append(income_d_sum_my)
            temp_list.append(get_answer(df, 'JYYYEJCBXX_LastYearSale'))
            income_rate_max_my = max(temp_list)
            income_rate_min_my = min(temp_list)
            if income_rate_max_my != 0:
                income_diff_rate_my = abs(1 - income_rate_min_my / income_rate_max_my)
            else:
                income_diff_rate_my = -9999.0
            self.variables[
                'income_rate_max_my'] = income_rate_max_my / 10000 if income_rate_max_my != -9999 else -9999.0
            self.variables[
                'income_rate_min_my'] = income_rate_min_my / 10000 if income_rate_min_my != -9999 else -9999.0
            self.variables['income_diff_rate_my'] = income_diff_rate_my
            # 规则17
            # 多项营业额最大值 - 销售模式
            # 多项营业额最小值 - 销售模式
            # 多项营业额差异最大比例 - 销售模式
            temp_list = []
            temp_list1 = df[(df['question_no'] == 'JYXX_MSMC_YearBusinessVolume') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            temp_list2 = df[(df['question_no'] == 'JYXX_MSMC_BusinessVolumeProp') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            if len(temp_list1) == 0 or len(temp_list2) == 0:
                business_amt_max_my = -9999.0
                business_amt_min_my = -9999.0
                business_diff_rate_my = -9999.0
            else:
                for i in range(len(temp_list1)):
                    if float(temp_list2[i]) != 0:
                        temp_value = float(temp_list1[i]) / float(temp_list2[i])
                        temp_list.append(temp_value)
                business_amt_max_my = max(temp_list)
                business_amt_min_my = min(temp_list)
                if business_amt_max_my != 0:
                    business_diff_rate_my = abs(1 - business_amt_min_my / business_amt_max_my)
                else:
                    business_diff_rate_my = -9999.0
            self.variables[
                'business_amt_max_my'] = business_amt_max_my / 10000 if business_amt_max_my != -9999 else -9999.0
            self.variables[
                'business_amt_min_my'] = business_amt_min_my / 10000 if business_amt_min_my != -9999 else -9999.0
            self.variables['business_diff_rate_my'] = business_diff_rate_my
            # 规则18
            # 多项营业额最大值 - 大客户
            # 多项营业额最小值 - 大客户
            # 多项营业额差异最大比例 - 大客户
            temp_list = []
            temp_list1 = df[(df['question_no'] == 'JYXX_IDC_YearBusinessVolume') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            temp_list2 = df[(df['question_no'] == 'JYXX_IDC_BusinessVolumeProp') & (df['answer_content'] != '')][
                'answer_content'].to_list()
            if len(temp_list1) == 0 or len(temp_list2) == 0:
                business_amt_max_g_my = -9999.0
                business_amt_min_g_my = -9999.0
                business_diff_rate_g_my = -9999.0
            else:
                for i in range(len(temp_list1)):
                    if float(temp_list2[i]) != 0:
                        temp_value = float(temp_list1[i]) / float(temp_list2[i])
                        temp_list.append(temp_value)
                business_amt_max_g_my = max(temp_list)
                business_amt_min_g_my = min(temp_list)
                if business_amt_max_g_my != 0:
                    business_diff_rate_g_my = abs(1 - business_amt_min_g_my / business_amt_max_g_my)
                else:
                    business_diff_rate_g_my = -9999.0
            self.variables[
                'business_amt_max_g_my'] = business_amt_max_g_my / 10000 if business_amt_max_g_my != -9999 else -9999.0
            self.variables[
                'business_amt_min_g_my'] = business_amt_min_g_my / 10000 if business_amt_min_g_my != -9999 else -9999.0
            self.variables['business_diff_rate_g_my'] = business_diff_rate_g_my
            # 规则19
            # 去年预测净利润率
            # 整体净利润率
            # 去年净利润差异绝对值
            temp_value1 = get_answer(df, 'JYLR_LastYearValue')
            temp_value2 = get_answer(df, 'JYYYEJCBXX_LastYearSale')
            if temp_value1 == -9999 or temp_value2 in [-9999, 0]:
                last_year_profit_rate_my = -9999.0
            else:
                last_year_profit_rate_my = temp_value1 / temp_value2
            overall_profit_rate_my = get_answer(df, 'JYLR_NetProfit')
            if last_year_profit_rate_my == -9999 or overall_profit_rate_my == -9999:
                gap_last_year_overall_profit_my = -9999.0
            else:
                gap_last_year_overall_profit_my = abs(last_year_profit_rate_my - overall_profit_rate_my)
            self.variables['last_year_profit_rate_my'] = last_year_profit_rate_my
            self.variables['overall_profit_rate_my'] = overall_profit_rate_my
            self.variables['gap_last_year_overall_profit_my'] = gap_last_year_overall_profit_my
            # 规则20
            # 前年预测净利润率
            # 整体净利润率
            # 前年净利润差异绝对值
            temp_value1 = get_answer(df, 'JYLR_BeforeYearValue')
            temp_value2 = get_answer(df, 'JYYYEJCBXX_BeforeLastYearSale')
            if temp_value1 == -9999 or temp_value2 in [-9999, 0]:
                prior_year_profit_rate_my = -9999.0
            else:
                prior_year_profit_rate_my = temp_value1 / temp_value2
            overall_profit_rate_my = get_answer(df, 'JYLR_NetProfit')
            if prior_year_profit_rate_my == -9999 or overall_profit_rate_my == -9999:
                gap_prior_year_overall_profit_my = -9999.0
            else:
                gap_prior_year_overall_profit_my = abs(prior_year_profit_rate_my - overall_profit_rate_my)
            self.variables['prior_year_profit_rate_my'] = prior_year_profit_rate_my
            self.variables['overall_profit_rate_my'] = overall_profit_rate_my
            self.variables['gap_prior_year_overall_profit_my'] = gap_prior_year_overall_profit_my
            # 规则21
            # 去年预测利润
            # 去年利润
            # 去年营业额和净利润差异绝对值
            temp_value1 = get_answer(df, 'JYYYEJCBXX_LastYearSale')
            temp_value2 = get_answer(df, 'JYLR_NetProfit')
            if temp_value1 == -9999 or temp_value2 == -9999:
                last_year_pred_net_profit_my = -9999.0
            else:
                last_year_pred_net_profit_my = temp_value1 * temp_value2
            last_year_net_profit_my = get_answer(df, 'JYLR_LastYearValue')
            if last_year_pred_net_profit_my == -9999 or last_year_net_profit_my == -9999:
                diff_last_year_net_profit_my = -9999.0
            else:
                if last_year_net_profit_my != 0:
                    diff_last_year_net_profit_my = abs(1 - last_year_pred_net_profit_my / last_year_net_profit_my)
                else:
                    diff_last_year_net_profit_my = -9999.0
            self.variables[
                'last_year_pred_net_profit_my'] = last_year_pred_net_profit_my / 10000 if last_year_pred_net_profit_my != -9999 else -9999.0
            self.variables[
                'last_year_net_profit_my'] = last_year_net_profit_my / 10000 if last_year_net_profit_my != -9999 else -9999.0
            self.variables['diff_last_year_net_profit_my'] = diff_last_year_net_profit_my
            # 规则22
            # 前年预测利润
            # 前年利润
            # 前年营业额和净利润差异绝对值
            temp_value1 = get_answer(df, 'JYYYEJCBXX_BeforeLastYearSale')
            temp_value2 = get_answer(df, 'JYLR_NetProfit')
            if temp_value1 == -9999 or temp_value2 == -9999:
                prior_year_pred_net_profit_my = -9999.0
            else:
                prior_year_pred_net_profit_my = temp_value1 * temp_value2
            prior_year_net_profit_my = get_answer(df, 'JYLR_BeforeYearValue')
            if prior_year_pred_net_profit_my == -9999 or prior_year_net_profit_my == -9999:
                diff_prior_year_net_profit_my = -9999.0
            else:
                if prior_year_net_profit_my != 0:
                    diff_prior_year_net_profit_my = abs(1 - prior_year_pred_net_profit_my / prior_year_net_profit_my)
                else:
                    diff_prior_year_net_profit_my = -9999.0
            self.variables[
                'prior_year_pred_net_profit_my'] = prior_year_pred_net_profit_my / 10000 if prior_year_pred_net_profit_my != -9999 else -9999.0
            self.variables[
                'prior_year_net_profit_my'] = prior_year_net_profit_my / 10000 if prior_year_net_profit_my != -9999 else -9999.0
            self.variables['diff_prior_year_net_profit_my'] = diff_prior_year_net_profit_my
            # 规则23
            # 扣除成本后的净利润
            # 去年净利润
            # 扣除成本后的净利润与去年净利润差异绝对值
            temp_value1 = get_answer(df, 'JYYYEJCBXX_LastYearSale')
            temp_value2 = get_answer(df, 'JYLR_GrossProfit')
            temp_value3 = get_answer(df, 'JYYYEJCBXX_MonExpenses')
            if temp_value1 == -9999 or temp_value2 == -9999 or temp_value3 == -9999:
                profit_sub_cost_my = -9999.0
            else:
                profit_sub_cost_my = temp_value1 * temp_value2 - temp_value3 * 12
            last_year_net_profit_my = get_answer(df, 'JYLR_LastYearValue')
            if profit_sub_cost_my == -9999 or last_year_net_profit_my == -9999:
                diff_profit_cost_my = -9999.0
            else:
                if last_year_net_profit_my != 0:
                    diff_profit_cost_my = abs(1 - profit_sub_cost_my / last_year_net_profit_my)
                else:
                    diff_profit_cost_my = -9999.0
            self.variables[
                'profit_sub_cost_my'] = profit_sub_cost_my / 10000 if profit_sub_cost_my != -9999 else -9999.0
            self.variables[
                'last_year_net_profit_my'] = last_year_net_profit_my / 10000 if last_year_net_profit_my != -9999 else -9999.0
            self.variables['diff_profit_cost_my'] = diff_profit_cost_my
            # 规则24
            # 近一年流水的经营性进账
            # 去年营业额
            # 近一年流水的经营性进账与去年营业额数据差异绝对值
            account_statement_sum_my = get_answer(df, 'LSJZXXX_Income')
            last_year_value_my = get_answer(df, 'JYYYEJCBXX_LastYearSale')
            if account_statement_sum_my == -9999 or last_year_value_my == -9999:
                account_statement_diff_my = -9999.0
            else:
                if last_year_value_my != 0:
                    account_statement_diff_my = abs(1 - account_statement_sum_my / last_year_value_my)
                else:
                    account_statement_diff_my = -9999.0
            self.variables[
                'account_statement_sum_my'] = account_statement_sum_my / 10000 if account_statement_sum_my != -9999 else -9999.0
            self.variables[
                'last_year_value_my'] = last_year_value_my / 10000 if last_year_value_my != -9999 else -9999.0
            self.variables['account_statement_diff_my'] = account_statement_diff_my
            # 规则25
            # 净利润率
            # 毛利润率
            profit_margin_my = get_answer(df, 'JYLR_NetProfit')
            gross_profit_margin_my = get_answer(df, 'JYLR_GrossProfit')
            self.variables['profit_margin_my'] = profit_margin_my
            self.variables['gross_profit_margin_my'] = gross_profit_margin_my
            # 规则26
            # 应收账款明细汇总
            # 应收账款总额
            accounts_receivable_sum_my = get_answer(df, 'ZCXX_AR_Summary')
            accounts_receivable_total_my = get_answer(df, 'ZCXX_AccountsReceivable')
            if accounts_receivable_sum_my == -9999:
                accounts_receivable_sum_my = 0
            if accounts_receivable_total_my == -9999:
                accounts_receivable_total_my = 0
            self.variables['accounts_receivable_sum_my'] = accounts_receivable_sum_my / 10000
            self.variables['accounts_receivable_total_my'] = accounts_receivable_total_my / 10000
            # 规则27
            # 应付账款明细汇总
            # 应付账款总额
            accounts_payable_sum_my = get_answer(df, 'FZXX_PayableDetails')
            accounts_payable_total_my = get_answer(df, 'FZXX_AccountsPayable')
            if accounts_payable_sum_my == -9999:
                accounts_payable_sum_my = 0
            if accounts_payable_total_my == -9999:
                accounts_payable_total_my = 0
            self.variables['accounts_payable_sum_my'] = accounts_payable_sum_my / 10000
            self.variables['accounts_payable_total_my'] = accounts_payable_total_my / 10000

    def cross_fw(self):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            # 规则1 所有店面去年一整年的加总营业额应小于等于去年一整年的营业额，且加总营业额>=去年一整年的营业额*80%。不满足时风险提示
            # （即加总营业额>去年营业额或加总营业额<去年营业额*80%）
            # income_rate_last_year_in_total_fw  所有店面去年一整年的加总营业额
            # income_rate_last_year_fw  去年一整年营业额
            income_rate_last_year_fw = get_answer(df, 'JYYYEXX_LastYearSale')  # 去年一整年营业额
            income_rate_last_year_in_total_fw = get_answer(df, 'JYXX_NOS_LastYearSale')
            temp_list = df[(df['question_no'] == 'JYXX_IsOwnStores') &
                           (df['answer_content'] == '是')]['answer_content'].to_list()
            if len(temp_list) == 0:
                income_rate_per_per = -9999.0
            else:
                if income_rate_last_year_fw == 0 or income_rate_last_year_in_total_fw == -9999:
                    income_rate_per_per = -9999.0
                else:
                    income_rate_per_per = 1 - abs(income_rate_last_year_in_total_fw / income_rate_last_year_fw)
            self.variables['income_rate_last_year_fw'] = income_rate_last_year_fw / 10000 \
                if income_rate_last_year_fw != -9999 else -9999.0
            self.variables['income_rate_last_year_in_total_fw'] = income_rate_last_year_in_total_fw / 10000 \
                if income_rate_last_year_in_total_fw != -9999 else -9999.0
            self.variables['income_rate_per_per'] = income_rate_per_per

            # 规则2 营业额占比总和不能大于1
            # income_rate_coll_per_fw  收款方式营业额占比
            # income_rate_coll_per_fw_diff 营业额占比与1差值
            temp_value = 0
            temp_list = df[(df['question_no'] == 'JYXX_PM_BusinessVolumeProp') &
                           (df['answer_content'] != '')]['answer_content'].to_list()  # 收款方式分占比
            if len(temp_list) == 0:
                income_rate_coll_per_fw = -9999.0
                income_rate_coll_per_fw_diff = -9999.0
            else:
                for i in range(len(temp_list)):
                    temp_value += float(temp_list[i])
                income_rate_coll_per_fw = temp_value
                income_rate_coll_per_fw_diff = 1 - income_rate_coll_per_fw
            self.variables['income_rate_coll_per_fw'] = income_rate_coll_per_fw
            self.variables['income_rate_coll_per_fw_diff'] = income_rate_coll_per_fw_diff

            # 规则3 收款方式营业额与对应占比反推营业额之间比较差异
            # 1、如果任一营业额值超过1000万（含），则差异不能大于10%；
            # 2、如果没有营业额超过1000万，则差异不能大于20%
            # income_rate_max1_coll_div_fw 收款方式营业额与对应占比反推营业额之间最大值
            # income_rate_min1_coll_div_fw 收款方式营业额与对应占比反推营业额之间最小值
            # income_rate_coll_div_diff_fw 收款方式营业额与对应占比反推营业额差异
            temp_list = []
            temp_list1 = df[(df['question_no'] == 'JYXX_PM_YearBusinessVolume') &
                            (df['answer_content'] != '')]['answer_content'].to_list()  # 收款方式分营业额
            temp_list2 = df[(df['question_no'] == 'JYXX_PM_BusinessVolumeProp') &
                            (df['answer_content'] != '')]['answer_content'].to_list()  # 收款方式分占比
            if len(temp_list1) == 0:
                income_rate_max1_coll_div_fw = -9999.0
                income_rate_min1_coll_div_fw = -9999.0
                income_rate_coll_div_diff_fw = -9999.0
            else:
                for i in range(len(temp_list1)):
                    if float(temp_list2[i]) != 0:
                        temp_value = float(temp_list1[i]) / float(temp_list2[i])
                        temp_list.append(temp_value)
                income_rate_max1_coll_div_fw = max(temp_list)
                income_rate_min1_coll_div_fw = min(temp_list)
                income_rate_coll_div_diff_fw = abs(1 - income_rate_max1_coll_div_fw /
                                                   income_rate_min1_coll_div_fw) \
                    if income_rate_min1_coll_div_fw != 0 else -9999.0
            self.variables['income_rate_max1_coll_div_fw'] = income_rate_max1_coll_div_fw / 10000 \
                if income_rate_max1_coll_div_fw != -9999 else -9999.0
            self.variables['income_rate_min1_coll_div_fw'] = income_rate_min1_coll_div_fw / 10000 \
                if income_rate_min1_coll_div_fw != -9999 else -9999.0
            self.variables['income_rate_coll_div_diff_fw'] = income_rate_coll_div_diff_fw

            # 规则4 营业额合计值（含生意收款方式、淡旺季）小于等于去年营业额，大于进行风险提示
            # income_rate_coll_fw 收款方式合计营业额
            # income_rate_season_fw 淡旺季方式合计营业额
            # income_rate_sum_fw 合计营业额
            income_rate_coll_fw = get_answer(df, 'JYXX_PM_YearBusinessVolume')
            income_rate_season_fw = 0
            if df[df['question_no'] == 'JYDWJ_IsLowBusySeason']['answer_content'].iloc[0] == '是':
                for m in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'],
                          ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt3 = get_answer(df, m[0])
                    m_list = df[df['question_no'] == m[1]]['answer_content'].tolist()
                    if len(m_list) > 0:
                        prop3 = str(m_list[0]).count('月')
                        income_rate_season_fw += amt3 * prop3
            else:
                income_rate_season_fw = -9999.0
            income_rate_sum_fw = max(income_rate_coll_fw, income_rate_season_fw)
            self.variables['income_rate_sum_fw'] = income_rate_sum_fw / 10000 if income_rate_sum_fw != -9999 \
                else -9999.0

            # 规则5 营业额加权平均值（含生意收款方式、淡旺季）与去年营业额交叉比较。max与min，上下差异15%
            # income_rate_max_fw 营业额最大值
            # income_rate_min_fw 营业额最小值
            # income_diff_rate_fw 营业额差异
            temp_list = []
            temp_value1 = get_answer(df, 'JYXX_PM_YearBusinessVolume')
            temp_value2 = get_answer(df, 'JYXX_PM_BusinessVolumeProp')
            if temp_value1 == -9999 or temp_value2 == -9999 or temp_value2 == 0:
                pass
            else:
                temp_value = get_answer(df, 'JYXX_PM_YearBusinessVolume') / get_answer(df, 'JYXX_PM_BusinessVolumeProp')
                temp_list.append(temp_value)
            income_rate_season_fw = 0
            if df[df['question_no'] == 'JYDWJ_IsLowBusySeason']['answer_content'].iloc[0] == '是':
                for m in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'],
                          ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt3 = get_answer(df, m[0])
                    m_list = df[df['question_no'] == m[1]]['answer_content'].tolist()
                    if len(m_list) > 0:
                        prop3 = str(m_list[0]).count('月')
                        income_rate_season_fw += amt3 * prop3
                temp_list.append(income_rate_season_fw)
            temp_list.append(get_answer(df, 'JYYYEXX_LastYearSale'))
            income_rate_max_fw = max(temp_list)
            income_rate_min_fw = min(temp_list)
            income_diff_rate_fw = abs(1 - income_rate_min_fw / income_rate_max_fw) if income_rate_max_fw != 0 else -9999
            self.variables['income_rate_max_fw'] = income_rate_max_fw / 10000 if income_rate_max_fw != -9999 \
                else -9999.0
            self.variables['income_rate_min_fw'] = income_rate_min_fw / 10000 if income_rate_min_fw != -9999 \
                else -9999.0
            self.variables['income_diff_rate_fw'] = income_diff_rate_fw

            # 规则6 经营成本中的每月总成本大于等于后续成本总和，注意年月区分
            # all_cost_monthly_fw 每月总成本
            # cost_monthly_in_total_fw 每月后续成本总和
            # all_cost_monthly_diff_fw 每月成本差异
            all_cost_monthly_fw = get_answer(df, 'JYCBXX_MonthTotalCost')
            cost_monthly_in_total_fw = get_answer(df, 'JYCBXX_MTC_MonthSummary')
            all_cost_monthly_diff_fw = all_cost_monthly_fw - cost_monthly_in_total_fw
            self.variables['all_cost_monthly_fw'] = all_cost_monthly_fw / 10000 \
                if all_cost_monthly_fw != -9999 else -9999.0
            self.variables['cost_monthly_in_total_fw'] = cost_monthly_in_total_fw / 10000 \
                if cost_monthly_in_total_fw != -9999 else -9999.0
            self.variables['all_cost_monthly_diff_fw'] = all_cost_monthly_diff_fw / 10000 \
                if all_cost_monthly_diff_fw != -9999 else -9999.0

            # 规则7 营业额-（月原材料*12+月费用成本*12）与净利润进行比较，上下差异20%
            # net_profit_last_year_fw 净利润金额
            # net_profit_without_all_cost_fw 除成本费用计算后净利润金额
            # net_profit_last_year_diff_fw 净利润差异
            month_cost_fw = get_answer(df, 'JYCBXX_MonthRawStockCost')
            month_money_cost_fw = get_answer(df, 'JYCBXX_MonthTotalCost')
            net_profit_last_year_fw = get_answer(df, 'JYLR_LastYearValue')
            income_rate_last_year_fw = get_answer(df, 'JYYYEXX_LastYearSale')
            if net_profit_last_year_fw == -9999 or net_profit_last_year_fw == 0:
                temp_value1 = -9999.0
                temp_value2 = -9999.0
            else:
                temp_value1 = income_rate_last_year_fw - month_cost_fw * 12 - month_money_cost_fw * 12
                temp_value2 = abs(1 - temp_value1 / net_profit_last_year_fw)
            net_profit_without_all_cost_fw = temp_value1
            net_profit_last_year_diff_fw = temp_value2
            self.variables['net_profit_last_year_fw'] = net_profit_last_year_fw / 10000 \
                if net_profit_last_year_fw != -9999 else -9999.0
            self.variables['net_profit_without_all_cost_fw'] = net_profit_without_all_cost_fw / 10000 \
                if net_profit_without_all_cost_fw != -9999 else -9999.0
            self.variables['net_profit_last_year_diff_fw'] = net_profit_last_year_diff_fw

            # 规则8 上传近一年流水的经营性进账与去年营业额数据差异20%
            # account_statement_sum_fw 近一年流水经营性进账
            # account_statement_diff_fw 近一年流水经营性进账与营业额差异
            account_statement_sum_fw = get_answer(df, 'LSJZXXX_Income')
            income_rate_last_year_fw = get_answer(df, 'JYYYEXX_LastYearSale')
            if income_rate_last_year_fw == -9999 or income_rate_last_year_fw == 0:
                temp_value = -9999.0
            else:
                temp_value = abs(1 - account_statement_sum_fw / income_rate_last_year_fw)
            account_statement_diff_fw = temp_value
            self.variables['account_statement_sum_fw'] = account_statement_sum_fw / 10000 \
                if account_statement_sum_fw != -9999 else -9999.0
            self.variables['account_statement_diff_fw'] = account_statement_diff_fw

            # 规则9 去年净利润\去年一整年营业额-净利润率的绝对值大于等于5%,去年数据上下差异浮动5%
            # net_profit_per_last_year_fw 净利润率
            # net_profit_per_calculate_last_year_fw 计算后净利润率
            # net_profit_per_diff_fw 净利润率差异
            net_profit_per_last_year_fw = get_answer(df, 'JYLR_NetProfit')
            income_rate_last_year_fw = get_answer(df, 'JYYYEXX_LastYearSale')
            net_profit_last_year_fw = get_answer(df, 'JYLR_LastYearValue')
            if net_profit_per_last_year_fw == -9999 or \
                    income_rate_last_year_fw == -9999 or income_rate_last_year_fw == 0:
                temp_value = -9999.0
                temp_value1 = -9999.0
            else:
                temp_value = net_profit_last_year_fw / income_rate_last_year_fw
                temp_value1 = abs(temp_value - net_profit_per_last_year_fw)
            net_profit_per_calculate_last_year_fw = temp_value
            net_profit_per_diff_fw = temp_value1
            self.variables['net_profit_per_last_year_fw'] = net_profit_per_last_year_fw
            self.variables['net_profit_per_calculate_last_year_fw'] = net_profit_per_calculate_last_year_fw
            self.variables['net_profit_per_diff_fw'] = net_profit_per_diff_fw

            # 规则10 前年净利润\前年一整年营业额-净利润率的绝对值大于等于8%前年数据上下差异浮动8%
            # net_profit_per_calculate_yb_last_year_fw 计算后前年净利润率
            # net_profit_per_diff_yb_fw 前年净利润率差异
            net_profit_per_last_year_fw = get_answer(df, 'JYLR_NetProfit')
            net_profit_yb_last_year_fw = get_answer(df, 'JYLR_BeforeYearValue')
            income_yb_rate_last_year_fw = get_answer(df, 'JYYYEXX_BeforeLastYearSale')
            if net_profit_per_last_year_fw == -9999 or net_profit_yb_last_year_fw == -9999 or \
                    income_yb_rate_last_year_fw == -9999 or income_yb_rate_last_year_fw == 0:
                temp_value = -9999.0
                temp_value1 = -9999.0
            else:
                temp_value = net_profit_yb_last_year_fw / income_yb_rate_last_year_fw
                temp_value1 = abs(temp_value - net_profit_per_last_year_fw)
            net_profit_per_calculate_yb_last_year_fw = temp_value
            net_profit_per_diff_yb_fw = temp_value1
            self.variables[
                'net_profit_per_calculate_yb_last_year_fw'] = net_profit_per_calculate_yb_last_year_fw
            self.variables['net_profit_per_diff_yb_fw'] = net_profit_per_diff_yb_fw

            # 规则11 去年一整年的营业额*净利润率与去年净利润比，差异率上下30%
            # net_profit_last_year_calculate_fw 计算后净利润
            # net_profit_last_year_diff_1_fw 净利润差异
            income_rate_last_year_fw = get_answer(df, 'JYYYEXX_LastYearSale')
            net_profit_per_last_year_fw = get_answer(df, 'JYLR_NetProfit')
            net_profit_last_year_fw = get_answer(df, 'JYLR_LastYearValue')
            if income_rate_last_year_fw == -9999 or net_profit_per_last_year_fw == -9999 or \
                    net_profit_last_year_fw == -9999 or net_profit_last_year_fw == 0:
                temp_value1 = -9999.0
                temp_value2 = -9999.0
            else:
                temp_value1 = income_rate_last_year_fw * net_profit_per_last_year_fw
                temp_value2 = abs(1 - temp_value1 / net_profit_last_year_fw)
            net_profit_last_year_calculate_fw = temp_value1
            net_profit_last_year_diff_fw = temp_value2
            self.variables['net_profit_last_year_calculate_fw'] = net_profit_last_year_calculate_fw / 10000 \
                if net_profit_last_year_calculate_fw != -9999 else -9999.0
            self.variables['net_profit_last_year_diff_1_fw'] = net_profit_last_year_diff_fw

            # 规则12 前年一整年的营业额*净利润率与前年净利润比，差异率上下30%
            # net_profit_yb_last_year_calculate_fw 计算后前年净利润
            # net_profit_yb_last_year_diff_fw 前年净利润差异
            net_profit_per_last_year_fw = get_answer(df, 'JYLR_NetProfit')
            net_profit_yb_last_year_fw = get_answer(df, 'JYLR_BeforeYearValue')
            income_yb_rate_last_year_fw = get_answer(df, 'JYYYEXX_BeforeLastYearSale')
            if net_profit_per_last_year_fw == -9999 or income_yb_rate_last_year_fw == -9999 or \
                    net_profit_yb_last_year_fw == -9999 or net_profit_yb_last_year_fw == 0:
                temp_value1 = -9999.0
                temp_value2 = -9999.0
            else:
                temp_value1 = income_yb_rate_last_year_fw * net_profit_per_last_year_fw
                temp_value2 = abs(1 - temp_value1 / net_profit_yb_last_year_fw)
            net_profit_yb_last_year_calculate_fw = temp_value1
            net_profit_yb_last_year_diff_fw = temp_value2
            self.variables['net_profit_yb_last_year_calculate_fw'] = net_profit_yb_last_year_calculate_fw / 10000 \
                if net_profit_yb_last_year_calculate_fw != -9999 else -9999.0
            self.variables['net_profit_yb_last_year_diff_fw'] = net_profit_yb_last_year_diff_fw

            # 规则13 应收账款明细汇总应小于等于应收账款总额
            # debt_receivable_total_fw 总应收账款
            # debt_receivable_detail_fw 应收账款明细
            debt_receivable_total_fw = get_answer(df, 'ZCXX_AccountsReceivable')
            debt_receivable_detail_fw = get_answer(df, 'ZCXX_AR_Money')
            if debt_receivable_total_fw == -9999:
                debt_receivable_total_fw = 0
            if debt_receivable_detail_fw == -9999:
                debt_receivable_detail_fw = 0
            self.variables['debt_receivable_total_fw'] = debt_receivable_total_fw / 10000
            self.variables['debt_receivable_detail_fw'] = debt_receivable_detail_fw / 10000

            # 规则14 应付账款明细金额汇总应该小于等于应付账款总额
            # debt_payable_total_fw 总应付账款
            # debt_payable_detail_fw 应付账款明细
            debt_payable_total_fw = get_answer(df, 'FZXX_AccountsPayable')
            debt_payable_detail_fw = get_answer(df, 'FZXX_AccountsMoney')
            if debt_payable_total_fw == -9999:
                debt_payable_total_fw = 0
            if debt_payable_detail_fw == -9999:
                debt_payable_detail_fw = 0
            self.variables['debt_payable_total_fw'] = debt_payable_total_fw / 10000
            self.variables['debt_payable_detail_fw'] = debt_payable_detail_fw / 10000

    def cross_sc(self):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            # 规则1 业务类型 营业额占比总值不能大于1
            # income_rate_mode_per_sc  业务类型方式总营业额占比
            temp_value = 0
            temp_list = df[(df['question_no'] == 'JYXX_BT_BusinessVolumeProp') &
                           (df['answer_content'] != '')]['answer_content'].to_list()
            if len(temp_list) == 0:
                income_rate_mode_per_sc = -9999.0
            else:
                for i in range(len(temp_list)):
                    temp_value += float(temp_list[i])
                income_rate_mode_per_sc = temp_value
            self.variables['income_rate_mode_per_sc'] = income_rate_mode_per_sc

            # 规则2 产品 营业额占比总值不能大于1
            # income_rate_product_per_sc 产品方式总营业额占比
            temp_value = 0
            temp_list = df[(df['question_no'] == 'JYXX_PT_BusinessVolumeProp') &
                           (df['answer_content'] != '')]['answer_content'].to_list()
            if len(temp_list) == 0:
                income_rate_product_per_sc = -9999.0
            else:
                for i in range(len(temp_list)):
                    temp_value += float(temp_list[i])
                income_rate_product_per_sc = temp_value
            self.variables['income_rate_product_per_sc'] = income_rate_product_per_sc

            # 规则3 客户 营业额占比总值不能大于1
            # income_rate_customer_per_sc 客户方式总营业额占比
            temp_value = 0
            temp_list = df[(df['question_no'] == 'JYXX_LPC_BusinessVolumeProp') &
                           (df['answer_content'] != '')]['answer_content'].to_list()
            if len(temp_list) == 0:
                income_rate_customer_per_sc = -9999.0
            else:
                for i in range(len(temp_list)):
                    temp_value += float(temp_list[i])
                income_rate_customer_per_sc = temp_value
            self.variables['income_rate_customer_per_sc'] = income_rate_customer_per_sc

            # 规则4 营业额合计值（含业务类型、产品分类、下游客户、淡旺季）小于等于去年营业额，大于进行风险提示
            # income_rate_last_year_sc 去年一整年营业额
            # income_rate_mode_sc 业务类型合计营业额
            # income_rate_product_sc 产品合计营业额
            # income_rate_customer_sc 客户合计营业额
            # income_rate_season_sc 淡旺季合计营业额
            income_rate_last_year_sc = get_answer(df, 'JYYYEXX_LastYearSale')
            income_rate_mode_sc = get_answer(df, 'JYXX_BT_YearBusinessVolume')
            income_rate_product_sc = get_answer(df, 'JYXX_PT_YearBusinessVolume')
            income_rate_customer_sc = get_answer(df, 'JYXX_LPC_YearBusinessVolume')
            income_rate_season_sc = 0
            if df[df['question_no'] == 'JYDWJ_IsLowBusySeason']['answer_content'].iloc[0] == '是':
                for m in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'],
                          ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                          ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                    amt3 = get_answer(df, m[0])
                    m_list = df[df['question_no'] == m[1]]['answer_content'].tolist()
                    if len(m_list) > 0:
                        prop3 = str(m_list[0]).count('月')
                        income_rate_season_sc += amt3 * prop3
            else:
                income_rate_season_sc = -9999.0
            income_rate_sum_sc = max(
                income_rate_mode_sc, income_rate_product_sc, income_rate_customer_sc, income_rate_season_sc)
            self.variables['income_rate_sum_sc'] = income_rate_sum_sc / 10000
            self.variables['income_rate_last_year_sc'] = income_rate_last_year_sc / 10000

            # 规则5 营业额加权平均值（含业务类型、产品分类、下游客户、淡旺季）与去年营业额交叉比较。max与min，上下差异15%
            # income_rate_max_sc 营业额最大值
            # income_rate_min_sc 营业额最小值
            # income_diff_rate_sc 营业额差异
            temp_list = []
            temp_value1 = get_answer(df, 'JYXX_BT_YearBusinessVolume')
            temp_value2 = get_answer(df, 'JYXX_BT_BusinessVolumeProp')
            if temp_value1 == -9999.0 or temp_value2 == -9999.0 or temp_value2 == 0:
                pass
            else:
                temp_value = get_answer(df, 'JYXX_BT_YearBusinessVolume') / get_answer(df, 'JYXX_BT_BusinessVolumeProp')
                temp_list.append(temp_value)
            temp_value1 = get_answer(df, 'JYXX_PT_YearBusinessVolume')
            temp_value2 = get_answer(df, 'JYXX_PT_BusinessVolumeProp')
            if temp_value1 == -9999.0 or temp_value2 == -9999.0 or temp_value2 == 0:
                pass
            else:
                temp_value = get_answer(df, 'JYXX_PT_YearBusinessVolume') / get_answer(df, 'JYXX_PT_BusinessVolumeProp')
                temp_list.append(temp_value)
            temp_value1 = get_answer(df, 'JYXX_LPC_YearBusinessVolume')
            temp_value2 = get_answer(df, 'JYXX_LPC_BusinessVolumeProp')
            if temp_value1 == -9999.0 or temp_value2 == -9999.0 or temp_value2 == 0:
                pass
            else:
                temp_value = get_answer(df, 'JYXX_LPC_YearBusinessVolume') / get_answer(df,
                                                                                        'JYXX_LPC_BusinessVolumeProp')
                temp_list.append(temp_value)
            if df[df['question_no'] == 'JYDWJ_IsLowBusySeason']['answer_content'].iloc[0] == '是':
                temp_list.append(income_rate_season_sc)
            temp_list.append(get_answer(df, 'JYYYEXX_LastYearSale'))
            income_rate_max_sc = max(temp_list)
            income_rate_min_sc = min(temp_list)
            if income_rate_max_sc != 0:
                income_diff_rate_sc = abs(1 - income_rate_min_sc / income_rate_max_sc)
            else:
                income_diff_rate_sc = -9999.0
            self.variables['income_rate_max_sc'] = income_rate_max_sc / 10000 \
                if income_rate_max_sc != -9999 else -9999.0
            self.variables['income_rate_min_sc'] = income_rate_min_sc / 10000 \
                if income_rate_min_sc != -9999 else -9999.0
            self.variables['income_diff_rate_sc'] = income_diff_rate_sc

            # 规则6 业务类型 营业额与对应占比反推销售之间比较差异
            # 1、如果任一营业额值超过1000万（含），则差异不能大于10%；
            # 2、如果任一营业额值未超过1000万（含），则差异不能大于20%
            # income_rate_max1_mode_div_sc 业务类型营业额与对应占比反推营业额之间最大值
            # income_rate_min1_mode_div_sc 业务类型营业额与对应占比反推营业额之间最小值
            # income_rate_mode_div_diff_sc 业务类型营业额与对应占比反推营业额差异
            temp_list = []
            temp_list1 = df[(df['question_no'] == 'JYXX_BT_YearBusinessVolume') &
                            (df['answer_content'] != '')]['answer_content'].to_list()
            temp_list2 = df[(df['question_no'] == 'JYXX_BT_BusinessVolumeProp') &
                            (df['answer_content'] != '')]['answer_content'].to_list()
            if len(temp_list1) == 0 or len(temp_list2) == 0:
                income_rate_max1_mode_div_sc = -9999.0
                income_rate_min1_mode_div_sc = -9999.0
                income_rate_mode_div_diff_sc = -9999.0
            else:
                for i in range(len(temp_list1)):
                    if float(temp_list2[i]) != 0:
                        temp_value = float(temp_list1[i]) / float(temp_list2[i])
                        temp_list.append(temp_value)
                income_rate_max1_mode_div_sc = max(temp_list)
                income_rate_min1_mode_div_sc = min(temp_list)
                if income_rate_max1_mode_div_sc != 0:
                    income_rate_mode_div_diff_sc = abs(1 - income_rate_min1_mode_div_sc /
                                                       income_rate_max1_mode_div_sc)
                else:
                    income_rate_mode_div_diff_sc = -9999.0
            self.variables['income_rate_max1_mode_div_sc'] = income_rate_max1_mode_div_sc / 10000 \
                if income_rate_max1_mode_div_sc != -9999 else -9999.0
            self.variables['income_rate_min1_mode_div_sc'] = income_rate_min1_mode_div_sc / 10000 \
                if income_rate_min1_mode_div_sc != -9999 else -9999.0
            self.variables['income_rate_mode_div_diff_sc'] = income_rate_mode_div_diff_sc

            # 规则7 产品 营业额与对应占比反推销售之间比较差异
            # 1、如果任一营业额值超过1000万（含），则差异不能大于10%；
            # 2、如果任一营业额值未超过1000万（含），则差异不能大于20%
            # income_rate_max1_product_div_sc 产品营业额与对应占比反推营业额之间最大值
            # income_rate_min1_product_div_sc 产品营业额与对应占比反推营业额之间最小值
            # income_rate_product_div_diff_sc 产品营业额与对应占比反推营业额差异
            temp_list = []
            temp_list1 = df[(df['question_no'] == 'JYXX_PT_YearBusinessVolume') &
                            (df['answer_content'] != '')]['answer_content'].to_list()
            temp_list2 = df[(df['question_no'] == 'JYXX_PT_BusinessVolumeProp') &
                            (df['answer_content'] != '')]['answer_content'].to_list()
            if len(temp_list1) == 0 or len(temp_list2) == 0:
                income_rate_max1_product_div_sc = -9999.0
                income_rate_min1_product_div_sc = -9999.0
                income_rate_product_div_diff_sc = -9999.0
            else:
                for i in range(len(temp_list1)):
                    if float(temp_list2[i]):
                        temp_value = float(temp_list1[i]) / float(temp_list2[i])
                        temp_list.append(temp_value)
                income_rate_max1_product_div_sc = max(temp_list)
                income_rate_min1_product_div_sc = min(temp_list)
                if income_rate_max1_product_div_sc != 0:
                    income_rate_product_div_diff_sc = abs(1 - income_rate_min1_product_div_sc /
                                                          income_rate_max1_product_div_sc)
                else:
                    income_rate_product_div_diff_sc = -9999.0
            self.variables['income_rate_max1_product_div_sc'] = income_rate_max1_product_div_sc / 10000 \
                if income_rate_max1_product_div_sc != -9999 else -9999.0
            self.variables['income_rate_min1_product_div_sc'] = income_rate_min1_product_div_sc / 10000 \
                if income_rate_min1_product_div_sc != -9999 else -9999.0
            self.variables['income_rate_product_div_diff_sc'] = income_rate_product_div_diff_sc

            # 规则8 客户 营业额与对应占比反推销售之间比较差异
            # 1、如果任一营业额值超过1000万（含），则差异不能大于10%；
            # 2、如果任一营业额值未超过1000万（含），则差异不能大于20%
            # income_rate_max1_customer_div_sc 客户营业额与对应占比反推营业额之间最大值
            # income_rate_min1_customer_div_sc 客户营业额与对应占比反推营业额之间最小值
            # income_rate_customer_div_diff_sc 客户营业额与对应占比反推营业额差异
            temp_list = []
            temp_list1 = df[(df['question_no'] == 'JYXX_LPC_YearBusinessVolume') &
                            (df['answer_content'] != '')]['answer_content'].to_list()
            temp_list2 = df[(df['question_no'] == 'JYXX_LPC_BusinessVolumeProp') &
                            (df['answer_content'] != '')]['answer_content'].to_list()
            if len(temp_list1) == 0 or len(temp_list2) == 0:
                income_rate_max1_customer_div_sc = -9999.0
                income_rate_min1_customer_div_sc = -9999.0
                income_rate_customer_div_diff_sc = -9999.0
            else:
                for i in range(len(temp_list1)):
                    if float(temp_list2[i]) != 0:
                        temp_value = float(temp_list1[i]) / float(temp_list2[i])
                        temp_list.append(temp_value)
                income_rate_max1_customer_div_sc = max(temp_list)
                income_rate_min1_customer_div_sc = min(temp_list)
                if income_rate_max1_customer_div_sc != 0:
                    income_rate_customer_div_diff_sc = abs(1 - income_rate_min1_customer_div_sc /
                                                           income_rate_max1_customer_div_sc)
                else:
                    income_rate_customer_div_diff_sc = -9999.0
            self.variables['income_rate_max1_customer_div_sc'] = income_rate_max1_customer_div_sc / 10000 \
                if income_rate_max1_customer_div_sc != -9999 else -9999.0
            self.variables['income_rate_min1_customer_div_sc'] = income_rate_min1_customer_div_sc / 10000 \
                if income_rate_max1_customer_div_sc != -9999 else -9999.0
            self.variables['income_rate_customer_div_diff_sc'] = income_rate_customer_div_diff_sc

            # 规则9 上传近一年流水的经营性进账与去年营业额数据差异20%
            # account_statement_sum_sc 近一年流水经营性进账
            # account_statement_diff_sc 近一年流水经营性进账与营业额差异
            account_statement_sum_sc = get_answer(df, 'LSJZXXX_Income')
            income_rate_last_year_sc = get_answer(df, 'JYYYEXX_LastYearSale')
            if income_rate_last_year_sc != 0:
                account_statement_diff_sc = abs(1 - account_statement_sum_sc / income_rate_last_year_sc)
            else:
                account_statement_diff_sc = -9999.0
            self.variables['account_statement_sum_sc'] = account_statement_sum_sc / 10000 \
                if account_statement_sum_sc != -9999 else -9999.0
            self.variables['account_statement_diff_sc'] = account_statement_diff_sc

            # 规则10 去年净利润\去年一整年营业额-净利润率的绝对值大于等于5%,去年数据上下差异浮动5%
            # net_profit_per_last_year_sc 净利润率
            # net_profit_per_calculate_last_year_sc 计算后净利润率
            # net_profit_per_diff_sc 净利润率差异
            net_profit_per_last_year_sc = get_answer(df, 'JYLR_NetProfit')
            net_profit_last_year_sc = get_answer(df, 'JYLR_LastYearValue')
            income_rate_last_year_sc = get_answer(df, 'JYYYEXX_LastYearSale')
            if income_rate_last_year_sc == 0 or net_profit_per_last_year_sc == -9999 \
                    or net_profit_last_year_sc == -9999:
                net_profit_per_calculate_last_year_sc = -9999.0
                net_profit_per_diff_sc = -9999.0
            else:
                net_profit_per_calculate_last_year_sc = net_profit_last_year_sc / income_rate_last_year_sc \
                    if income_rate_last_year_sc != -9999 else -9999.0
                net_profit_per_diff_sc = abs(net_profit_per_calculate_last_year_sc - net_profit_per_last_year_sc) \
                    if net_profit_per_calculate_last_year_sc != -9999 else -9999.0
            self.variables['net_profit_per_last_year_sc'] = net_profit_per_last_year_sc
            self.variables['net_profit_per_calculate_last_year_sc'] = net_profit_per_calculate_last_year_sc
            self.variables['net_profit_per_diff_sc'] = net_profit_per_diff_sc

            # 规则11 前年净利润\前年一整年营业额-净利润率的绝对值大于等于8%前年数据上下差异浮动8%
            # net_profit_per_calculate_yb_last_year_sc 计算后前年净利润率
            # net_profit_per_diff_yb_sc 前年净利润率差异
            net_profit_per_last_year_sc = get_answer(df, 'JYLR_NetProfit')
            net_profit_yb_last_year_sc = get_answer(df, 'JYLR_BeforeYearValue')
            income_yb_rate_last_year_sc = get_answer(df, 'JYYYEXX_BeforeLastYearSale')
            if income_yb_rate_last_year_sc == 0 or net_profit_yb_last_year_sc == -9999 or \
                    net_profit_per_last_year_sc == -9999:
                net_profit_per_calculate_yb_last_year_sc = -9999.0
                net_profit_per_diff_yb_sc = -9999.0
            else:
                net_profit_per_calculate_yb_last_year_sc = net_profit_yb_last_year_sc / income_yb_rate_last_year_sc if \
                    income_yb_rate_last_year_sc != -9999 else -9999.0
                net_profit_per_diff_yb_sc = abs(
                    net_profit_per_calculate_yb_last_year_sc - net_profit_per_last_year_sc) \
                    if net_profit_per_calculate_yb_last_year_sc != -9999 else -9999.0
            self.variables['net_profit_per_calculate_yb_last_year_sc'] = net_profit_per_calculate_yb_last_year_sc
            self.variables['net_profit_per_diff_yb_sc'] = net_profit_per_diff_yb_sc

            # 规则12 营业额-（月原材料*12+月费用成本*12）与净利润进行比较，上下差异20%
            # net_profit_last_year_sc 净利润
            # net_profit_without_all_cost_sc 除成本费用计算后净利润
            # net_profit_last_year_diff_sc 净利润差异
            month_cost_sc = get_answer(df, 'JYCBXX_MonthRawStockCost')
            month_money_cost_sc = get_answer(df, 'JYCBXX_MonthTotalCost')
            net_profit_last_year_sc = get_answer(df, 'JYLR_LastYearValue')
            if month_cost_sc != -9999 or month_money_cost_sc != -9999 or net_profit_last_year_sc != -9999 \
                    or net_profit_last_year_sc != 0:
                net_profit_without_all_cost_sc = income_rate_last_year_sc - month_cost_sc * 12 - month_money_cost_sc * 12
                net_profit_last_year_diff_sc = abs(1 - net_profit_without_all_cost_sc / net_profit_last_year_sc)
            else:
                net_profit_without_all_cost_sc = -9999.0
                net_profit_last_year_diff_sc = -9999.0
            self.variables['net_profit_last_year_sc'] = net_profit_last_year_sc / 10000 \
                if net_profit_last_year_sc != -9999 else -9999.0
            self.variables['net_profit_without_all_cost_sc'] = net_profit_without_all_cost_sc / 10000 \
                if net_profit_without_all_cost_sc != -9999 else -9999.0
            self.variables['net_profit_last_year_diff_sc'] = net_profit_last_year_diff_sc

            # 规则13 去年一整年的营业额*净利润率与去年净利润比，差异率上下30%
            # net_profit_last_year_calculate_sc 计算后净利润
            # net_profit_last_year_diff_1_sc 净利润差异
            income_rate_last_year_sc = get_answer(df, 'JYYYEXX_LastYearSale')
            net_profit_per_last_year_sc = get_answer(df, 'JYLR_NetProfit')
            net_profit_last_year_sc = get_answer(df, 'JYLR_LastYearValue')
            if income_rate_last_year_sc == -9999 or net_profit_per_last_year_sc == -9999 \
                    or net_profit_last_year_sc == -9999 or net_profit_last_year_sc == 0:
                net_profit_last_year_calculate_sc = -9999.0
                net_profit_last_year_diff_1_sc = -9999.0
            else:
                net_profit_last_year_calculate_sc = income_rate_last_year_sc * net_profit_per_last_year_sc
                net_profit_last_year_diff_1_sc = abs(1 - net_profit_last_year_calculate_sc / net_profit_last_year_sc) \
                    if net_profit_last_year_sc != -9999 else -9999.0
            self.variables['net_profit_last_year_sc'] = net_profit_last_year_sc / 10000 \
                if net_profit_last_year_sc != -9999 else -9999.0
            self.variables['net_profit_last_year_calculate_sc'] = net_profit_last_year_calculate_sc / 10000 \
                if net_profit_last_year_calculate_sc != -9999 else -9999.0
            self.variables['net_profit_last_year_diff_1_sc'] = net_profit_last_year_diff_1_sc

            # 规则14 前年一整年的营业额*净利润率与前年净利润比，差异率上下30%
            # net_profit_yb_last_year_calculate_sc 前年计算后净利润
            # net_profit_yb_last_year_diff_sc 前年净利润差异
            income_yb_rate_last_year_sc = get_answer(df, 'JYYYEXX_BeforeLastYearSale')
            net_profit_per_last_year_sc = get_answer(df, 'JYLR_NetProfit')
            net_profit_yb_last_year_sc = get_answer(df, 'JYLR_BeforeYearValue')
            if income_yb_rate_last_year_sc == -9999 or net_profit_per_last_year_sc == -9999 or \
                    net_profit_yb_last_year_sc == 0:
                net_profit_yb_last_year_calculate_sc = -9999.0
                net_profit_yb_last_year_diff_sc = -9999.0
            else:
                net_profit_yb_last_year_calculate_sc = income_yb_rate_last_year_sc * net_profit_per_last_year_sc
                net_profit_yb_last_year_diff_sc = abs(1 - net_profit_yb_last_year_calculate_sc /
                                                      net_profit_yb_last_year_sc) \
                    if net_profit_yb_last_year_sc != -9999 else -9999.0
            self.variables['net_profit_yb_last_year_sc'] = net_profit_yb_last_year_sc / 10000 \
                if net_profit_yb_last_year_sc != -9999 else -9999.0
            self.variables['net_profit_yb_last_year_calculate_sc'] = net_profit_yb_last_year_calculate_sc / 10000 \
                if net_profit_yb_last_year_calculate_sc != -9999 else -9999.0
            self.variables['net_profit_yb_last_year_diff_sc'] = net_profit_yb_last_year_diff_sc

            # 规则15 去年营业额 -（月原材料*12）与去年营业额*毛利率值进行比较，上下差异20%
            # gross_profit_without_raw_material_sc 除原材料成本计算毛利润
            # gross_profit_last_year_sc 毛利润
            # gross_profit_diff_sc 毛利润差异
            income_rate_last_year_sc = get_answer(df, 'JYYYEXX_LastYearSale')
            month_cost_sc = get_answer(df, 'JYCBXX_MonthRawStockCost')
            gross_profit_per_last_year_sc = get_answer(df, 'JYLR_GrossProfit')
            if month_cost_sc == -9999 or income_rate_last_year_sc == -9999 or income_rate_last_year_sc == 0 \
                    or gross_profit_per_last_year_sc == -9999 or gross_profit_per_last_year_sc == 0:
                gross_profit_without_raw_material_sc = -9999.0
                gross_profit_last_year_sc = -9999.0
                gross_profit_diff_sc = -9999.0
            else:
                gross_profit_without_raw_material_sc = income_rate_last_year_sc - month_cost_sc * 12
                gross_profit_last_year_sc = income_rate_last_year_sc * gross_profit_per_last_year_sc
                gross_profit_diff_sc = abs(1 - gross_profit_without_raw_material_sc / gross_profit_last_year_sc)
            self.variables['gross_profit_without_raw_material_sc'] = gross_profit_without_raw_material_sc / 10000 \
                if gross_profit_without_raw_material_sc != -9999 else -9999.0
            self.variables['gross_profit_last_year_sc'] = gross_profit_last_year_sc / 10000 \
                if gross_profit_last_year_sc != -9999 else -9999.0
            self.variables['gross_profit_diff_sc'] = gross_profit_diff_sc

            # 规则16 前年营业额 -（月原材料*12）与前年营业额*毛利率值进行比较，上下差异20%
            # gross_profit_yb_without_raw_material_sc 除原材料成本计算前年毛利润
            # gross_profit_yb_last_year_sc 前年毛利润
            # gross_profit_diff_1_sc 前年毛利润差异
            income_yb_rate_last_year_sc = get_answer(df, 'JYYYEXX_BeforeLastYearSale')
            month_cost_sc = get_answer(df, 'JYCBXX_MonthRawStockCost')
            gross_profit_per_last_year_sc = get_answer(df, 'JYLR_GrossProfit')
            if month_cost_sc == -9999 or income_yb_rate_last_year_sc == -9999 or income_yb_rate_last_year_sc == 0 \
                    or gross_profit_per_last_year_sc == -9999 or gross_profit_per_last_year_sc == 0:
                gross_profit_yb_without_raw_material_sc = -9999.0
                gross_profit_yb_last_year_sc = -9999.0
                gross_profit_diff_1_sc = -9999.0
            else:
                gross_profit_yb_without_raw_material_sc = income_yb_rate_last_year_sc - month_cost_sc * 12
                gross_profit_yb_last_year_sc = income_yb_rate_last_year_sc * gross_profit_per_last_year_sc
                gross_profit_diff_1_sc = abs(1 - gross_profit_yb_without_raw_material_sc / gross_profit_yb_last_year_sc)
            self.variables['gross_profit_yb_without_raw_material_sc'] = gross_profit_yb_without_raw_material_sc / 10000\
                if gross_profit_yb_without_raw_material_sc != -9999 else -9999.0
            self.variables['gross_profit_yb_last_year_sc'] = gross_profit_yb_last_year_sc / 10000 \
                if gross_profit_yb_last_year_sc != -9999 else -9999.0
            self.variables['gross_profit_diff_1_sc'] = gross_profit_diff_1_sc

            # 规则17 毛利润率大于净利润率
            # gross_profit_per_last_year_sc 毛利润率
            # net_profit_per_last_year_sc 净利润率
            self.variables['gross_profit_per_last_year_sc'] = gross_profit_per_last_year_sc
            self.variables['net_profit_per_last_year_sc'] = net_profit_per_last_year_sc

            # 规则18 经营成本中的每月总成本大于等于后续成本总和，注意年月区分
            # all_cost_monthly_sc 每月总成本
            # cost_monthly_in_total_sc 每月后续成本总和
            # all_cost_monthly_diff_sc 每月成本差异
            temp_value = 0
            temp_list = df[(df['question_no'].str.contains(
                'JYCBXX_MTC_MonthRent|JYCBXX_MTC_HS_MonExpenses|JYCBXX_MTC_MonthWaterAndElectricity'
                '|JYCBXX_MTC_MonthFinancialCost|JYCBXX_MTC_MonthOtherCost')) &
                           (df['answer_content'] != '')][
                'answer_content'].to_list()
            for i in range(len(temp_list)):
                temp_value += float(temp_list[i])
            all_cost_monthly_sc = get_answer(df, 'JYCBXX_MonthTotalCost')
            cost_monthly_in_total_sc = temp_value
            all_cost_monthly_diff_sc = all_cost_monthly_sc - cost_monthly_in_total_sc
            self.variables['all_cost_monthly_sc'] = all_cost_monthly_sc / 10000 \
                if all_cost_monthly_sc != -9999 else -9999.0
            self.variables['cost_monthly_in_total_sc'] = cost_monthly_in_total_sc / 10000
            self.variables['all_cost_monthly_diff_sc'] = all_cost_monthly_diff_sc / 10000

            # 规则19 应收账款明细汇总应小于等于应收账款总额
            # debt_receivable_total_sc 总应收账款
            # debt_receivable_detail_sc 应收账款明细
            debt_receivable_total_sc = get_answer(df, 'ZCXX_AccountsReceivable')
            debt_receivable_detail_sc = get_answer(df, 'ZCXX_AR_Money')
            if debt_receivable_total_sc == -9999:
                debt_receivable_total_sc = 0
            if debt_receivable_detail_sc == -9999:
                debt_receivable_detail_sc = 0
            self.variables['debt_receivable_total_sc'] = debt_receivable_total_sc / 10000
            self.variables['debt_receivable_detail_sc'] = debt_receivable_detail_sc / 10000

            # 规则20 设备明细现值汇总应小于等于设备现值总额
            # requipment_detail_price_sc 设备现值汇总
            # requipment_total_price_sc 设备现值总额
            requipment_detail_price_sc = get_answer(df, 'ZCXX_EV_PresentValue')
            requipment_total_price_sc = get_answer(df, 'ZCXX_EquipmentValue')
            if requipment_detail_price_sc == -9999:
                requipment_detail_price_sc = 0
            if requipment_total_price_sc == -9999:
                requipment_total_price_sc = 0
            self.variables['requipment_detail_price_sc'] = requipment_detail_price_sc / 10000
            self.variables['requipment_total_price_sc'] = requipment_total_price_sc / 10000

            # 规则21 应付账款明细金额汇总应该小于等于应付账款总额
            # debt_payable_total_sc 总应付账款
            # debt_payable_detail_sc 应付账款明细
            debt_payable_total_sc = get_answer(df, 'FZXX_AccountsPayable')
            debt_payable_detail_sc = get_answer(df, 'FZXX_AccountsMoney')
            if debt_payable_total_sc == -9999:
                debt_payable_total_sc = 0
            if debt_payable_detail_sc == -9999:
                debt_payable_detail_sc = 0
            self.variables['debt_payable_total_sc'] = debt_payable_total_sc / 10000
            self.variables['debt_payable_detail_sc'] = debt_payable_detail_sc / 10000

    # 判断是否有征信解析文件和流水解析文件
    def check_has_file(self):
        df = self.df.copy()
        # 业务申请流水号
        opera_no = self.full_msg.get('strategyParam').get('operaNo')
        query_data_array = self.full_msg.get('strategyParam').get('queryData')

        # 判断是否有流水文件
        sql_trans = '''
               select b.file_name
               from cus_rel_account a
               left JOIN trans_file_info b on a.id = b.cus_rel_account_id
               where a.out_apply_no = %(opera_no)s
               and b.file_name is not NULL
           '''
        df_trans = sql_to_df(sql=sql_trans, params={"opera_no": opera_no})
        if df_trans.empty:
            self.variables['trans_file_not_fund'] = 1
        # 判断是否有征信文件
        cus_no_list = []
        # 借款人cus_no
        cus_no_main = ""
        for data in query_data_array:
            if data["relation"] == "MAIN":
                cus_no_main = data.get('cusNo')
                cus_no_list.append(cus_no_main)
        # 担保人cus_no
        guar_cus_no_list = df[
            (df['question_no'].str.contains('BZRBF_GuarantorName')) & (pd.notna(df['answer_content'])) & (
                        df['answer_content'] != "")]['answer_content'].tolist()
        cus_no_list = cus_no_list + guar_cus_no_list
        sql_credit = '''
                       select * from risk_report_record where product_code = '07001' and report_main_cus_no in %(cus_no_list)s 
                   '''
        df_credit = sql_to_df(sql=sql_credit, params={"cus_no_list": cus_no_list})
        if not df_credit.empty:
            df_credit = df_credit.drop_duplicates(subset=['report_main_cus_no'], keep='last')
            # 判断是否有借款人征信
            df_credit_main = df_credit[df_credit['report_main_cus_no'] == cus_no_main]
            if df_credit_main.shape[0] > 0:
                request_status = df_credit_main['request_status'].tolist()[0]
                if request_status == 'NO_AUTH':
                    self.variables['credit_file_not_fund_main'] = 1
            else:
                self.variables['credit_file_not_fund_main'] = 1
            # 判断是否有担保人征信
            no_credit_guar_cus_no_list = []
            if len(guar_cus_no_list) > 0:
                for guar_cus_no in guar_cus_no_list:
                    df_credit_guar = df_credit[df_credit['report_main_cus_no'] == guar_cus_no]
                    if df_credit_guar.shape[0] > 0:
                        request_status = df_credit_guar['request_status'].tolist()[0]
                        if request_status == 'NO_AUTH':
                            self.variables['credit_file_not_fund_guar'] = 1
                            no_credit_guar_cus_no_list.append(guar_cus_no)
                    else:
                        self.variables['credit_file_not_fund_guar'] = 1
                        no_credit_guar_cus_no_list.append(guar_cus_no)
                # 查询没有征信担保人姓名
                if len(no_credit_guar_cus_no_list) > 0:
                    sql_cus = '''
                           select * from cus_basic where cus_no in %(no_credit_guar_cus_no_list)s
                       '''
                    df_cus = sql_to_df(sql=sql_cus, params={"no_credit_guar_cus_no_list": no_credit_guar_cus_no_list})
                    credit_file_not_fund_guar_name = ','.join(df_cus['cus_name'].tolist())
                    self.variables['credit_file_not_fund_guar_name'] = credit_file_not_fund_guar_name
        else:
            self.variables['credit_file_not_fund_main'] = 1
            self.variables['credit_file_not_fund_guar'] = 1

    def transform(self):
        self.df = self._basic_df()
        self.dic_df = self._dic_df()
        self.choice_industry()
        self.check_has_file()
