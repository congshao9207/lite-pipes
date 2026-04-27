from util.mysql_reader import sql_to_df
from mapping.tranformer import Transformer, get_answer, unstack_df
from pandas.tseries import offsets
import pandas as pd
import datetime
import numpy as np


class T00003(Transformer):
    """
    额度模型指标，仅清洗一次
    """

    def __init__(self):
        super().__init__()
        self.df = None
        self.variables = {
            "profit_end_month": 0,
            "this_year_net_profit": 0,
            "last_year_net_profit": 0,
            "before_last_year_net_profit": 0,
            "sale_end_month": 0,
            # "weight_year_sale_amt": 0,
            # "this_year_sale_amt": 0,
            # "last_year_sale_amt": 0,
            # "before_last_year_sale_amt": 0,
            "real_estate_net_worth": 0,
            "real_estate_prop": 0,
            # "asset_debt_ratio": 0,
            "interest_daily_amt": 0,
            "unsettled_business_loan_org_avg": 0,
            "unsettled_business_loan_org_cnt": 0,
            "unsettled_consume_loan_org_cnt": 0,
            "loan_credit_query_3month_cnt": 0,
            "total_credit_used_rate": 0,
            # "credit_overdrawn_min_payed_cnt": 0,
            # "main_business": 0,
            # "business_years": 0,
            # "owner_type": None,
            "invest_amt": 0,
            "invested_capital": 0,
            "invest_bonus": 0,
            "main_age": 0,
            # "net_asset_amt": 0,
            "regular_customer": 0,
            # "crm_client_rating": None,
            "loan_non_mortage_car_balance": 0,
            "fixed_term_deposit_balance": 0,
            "guar_type": 0,
            "guar_this_year_net_profit": 0,
            "guar_last_year_net_profit": 0,
            "guar_last_year_sale_amt": 0,
            "guar_real_estate_net_worth": 0,
            "guar_interest_daily_amt": 0,
            "guar_age": 0,
            "guar_unsettled_business_loan_org_avg": 0,
            "guar_unsettled_business_loan_org_cnt": 0,
            "guar_unsettled_consume_loan_org_cnt": 0,
            "guar_loan_credit_query_3month_cnt": 0,
            "guar_total_credit_used_rate": 0,
            "guar_credit_overdrawn_min_payed_cnt": 0,
            "guar_work_type": 0,
            "guar_annual_income": 0,
            "ff": 0,
            "guar_is_join_model_T1": 0,
            "guar_is_join_model_T2": 0,
            "guar_is_join_model_T3": 0
        }

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    # 获取调查报告数据
    def _basic_df_by_dcbg(self):
        # 调查报告基础信息表
        sql = '''
            select * from report_base_info where opera_no = %(opera_no)s
        '''
        df = sql_to_df(sql=sql, params={'opera_no': self.opera_no})
        df_grt = None
        df_asset = None
        df_credit = None
        df_loan = None
        if not df.empty:
            ser_no = df['ser_no'].tolist()[0]
            # 调查报告担保人信息表
            sql_grt = '''
                select * from report_grt_cus  where ser_no = %(ser_no)s
            '''
            df_grt = sql_to_df(sql=sql_grt, params={'ser_no': ser_no})
            # 调查报告资产负债信息
            sql_asset = '''
                select * from report_asset_debt_info where ser_no = %(ser_no)s
            '''
            df_asset = sql_to_df(sql=sql_asset, params={'ser_no': ser_no})
            # 调查报告征信信息
            sql_credit = '''
                select * from report_credit_info where ser_no = %(ser_no)s
            '''
            df_credit = sql_to_df(sql=sql_credit, params={'ser_no': ser_no})
            #
            sql_loan = '''
                select * from report_loan_info where ser_no = %(ser_no)s
            '''
            df_loan = sql_to_df(sql=sql_loan, params={'ser_no': ser_no})
        return df, df_grt, df_asset, df_credit, df_loan

    def _model_info(self):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            # 申请时月份数
            profit_end_month = get_answer(df, 'JYLR_NetProfitComplete')
            self.variables['profit_end_month'] = profit_end_month
            # 净利润
            this_year_net_profit = get_answer(df, 'JYLR_NPC_NetProfit') / 10000
            self.variables['this_year_net_profit'] = \
                this_year_net_profit / profit_end_month * 12 if profit_end_month != 0 else this_year_net_profit
            # 去年一整年净利润
            self.variables['last_year_net_profit'] = get_answer(df, 'JYLR_LastYearValue') / 10000
            # 前年一整年净利润
            self.variables['before_last_year_net_profit'] = get_answer(df, 'JYLR_BeforeYearValue') / 10000

            # 最近的半年流水结息及日均情况
            # int1 = get_answer(df, 'LSJZXXX_InterestSettlement')
            # # 上一次季度结息
            # int2 = get_answer(df, 'LSJZXXX_QuarterInterest')
            # int_cnt = (int1 > 0) + (int2 > 0)
            # 近6个月结息日均
            self.variables['interest_daily_amt'] = get_answer(df, 'LSJZXXX_AverageInterest') / 10000

            # 主营行业
            bus_list = df[df['question_no'] == 'DKGK_MainIndustry']['answer_content'].tolist()
            if len(bus_list) > 0:
                main_business = bus_list[0].split(',')[-1]
                self.variables['main_business'] = main_business
            # else:
            #     main_business = ''
            # self.variables['main_business'] = main_business

            # 主营行业的经营年限
            self.variables['business_years'] = get_answer(df, 'JYLS_BusinessYears')
            # 目前的经营场地是租赁的还是自有
            temp_list = df[df['question_no'] == 'JYLS_BusinessSiteLeasedOrOwned']['answer_content'].tolist()
            if len(temp_list) > 0:
                # 经营地是自有还是租赁
                self.variables['owner_type'] = temp_list[0]

            # 对外投资金额
            self.variables['invest_amt'] = get_answer(df, 'DWTZ_ForeignInvestmentAmount')
            # 未来一年继续投入的资金
            self.variables['invested_capital'] = get_answer(df, 'DWTZ_FundsForNextYear') / 10000
            # 对外投资分红
            self.variables['invest_bonus'] = get_answer(df, 'DWTZ_BonusNearly') / 10000

    def _model_info_dcbg(self, df):
        # 获取借款人cus_no
        cus_no = ""
        # 申请时月份数
        profit_end_month = df[df['cus_no'] == cus_no]['sale_end_month'].tolist()[0]
        self.variables['profit_end_month'] = profit_end_month
        # 净利润
        this_year_net_profit = df[df['cus_no'] == cus_no]['sale_rate_current_month'].tolist()[0]
        self.variables['this_year_net_profit'] = \
            this_year_net_profit / profit_end_month * 12 if profit_end_month != 0 else this_year_net_profit
        # 去年一整年净利润
        self.variables['last_year_net_profit'] = df[df['cus_no'] == cus_no]['net_profit_last'].tolist()[0]
        # 前年一整年净利润
        self.variables['before_last_year_net_profit'] = df[df['cus_no'] == cus_no]['net_profit_before_last'].tolist()[0]
        # 近6个月结息日均
        self.variables['interest_daily_amt'] = df[df['cus_no'] == cus_no]['interest_avg'].tolist()[0]
        self.variables['main_business'] = df[df['cus_no'] == cus_no]['cll_type'].tolist()[0]
        # 主营行业的经营年限
        self.variables['business_years'] = df[df['cus_no'] == cus_no]['working_years'].tolist()[0]
        # 目前的经营场地是租赁的还是自有  调查报告没有
        self.variables['owner_type'] = ""
        # 对外投资金额  调查报告没有
        self.variables['invest_amt'] = 0
        # 未来一年继续投入的资金  调查报告没有
        self.variables['invested_capital'] = 0
        # 对外投资分红
        self.variables['invest_bonus'] = df[df['cus_no'] == cus_no]['invest_income'].tolist()[0]

    def _sale_amt_var(self):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            # 申请时月份数
            sale_end_month = max(get_answer(df, 'JYYYEJCBXX_AsOfThisYearMon'),
                                 get_answer(df, 'JYLR_NetProfitComplete'),
                                 get_answer(df, 'JYYYEXX_AsOfThisYearMon'))
            self.variables['sale_end_month'] = sale_end_month
            # 当年营业额
            this_year_sale_amt = max(get_answer(df, 'JYYYEJCBXX_AOTYM_Sale'),
                                     get_answer(df, 'NGCLXX_AOTYM_Sale'),
                                     get_answer(df, 'JYYYEXX_AOTYM_Sale'))
            # 上年营业额
            last_year_sale_amt = max(get_answer(df, 'JYYYEJCBXX_LastYearSale'),
                                     get_answer(df, 'NGCLXX_LastYearSale'),
                                     get_answer(df, 'JYYYEXX_LastYearSale'))
            this_year_sale_amt = this_year_sale_amt / sale_end_month * 12 if sale_end_month != 0 else this_year_sale_amt
            self.variables['this_year_sale_amt'] = this_year_sale_amt/10000
            self.variables['last_year_sale_amt'] = last_year_sale_amt / 10000
            # 前年营业额
            before_last_year_sale_amt = max(get_answer(df, 'JYYYEJCBXX_BeforeLastYearSale'),
                                            get_answer(df, 'NGCLXX_BeforeLastYearSale'),
                                            get_answer(df, 'JYYYEXX_BeforeLastYearSale'))
            self.variables['before_last_year_sale_amt'] = before_last_year_sale_amt / 10000
            # 4套行业问卷 所有的经营信息里的年销售额 算术平均
            # amt1, prop1 = get_answer(df, 'JYXX_SPC_SalesMoney'), get_answer(df, 'JYXX_SPC_SalesProportion')
            # 贸易行业-销售模式
            amt1, prop1 = get_answer(df, 'JYXX_MSMC_YearBusinessVolume'), get_answer(df, 'JYXX_MSMC_BusinessVolumeProp')
            sale_amt1 = amt1 / prop1 if prop1 > 0 else amt1
            # amt2, prop2 = get_answer(df, 'JYXX_MASC_BusMoney'), get_answer(df, 'JYXX_MASC_BusProportion')
            # 贸易行业-下游客户
            amt2, prop2 = get_answer(df, 'JYXX_IDC_YearBusinessVolume'), get_answer(df, 'JYXX_IDC_BusinessVolumeProp')
            sale_amt2 = amt2 / prop2 if prop2 > 0 else amt2
            # 4个行业-淡旺季
            sale_amt3 = 0
            # for m in [['JYDWJ_LowSeason_MonSale', 'JYDWJ_LowSeason'], ['JYDWJ_BusySeason_MonSale', 'JYDWJ_BusySeason'],
            #           ['JYDWJ_FlatSeason_MonSale', 'JYDWJ_FlatSeason']]:
            #     amt3 = get_answer(df, m[0])
            #     m_list = df[df['question_no'] == m[1]]['answer_content'].tolist()
            #     if len(m_list) > 0:
            #         prop3 = str(m_list[0]).count('月')
            #         sale_amt3 += amt3 * prop3
            for m in [['JYDWJ_LS_MonSale', 'JYDWJ_LowSeason'], ['JYDWJ_BS_MonSale', 'JYDWJ_BusySeason'],
                      ['JYDWJ_FS_MonSale', 'JYDWJ_FlatSeason']]:
                amt3 = get_answer(df, m[0])
                m_list = df[df['question_no'] == m[1]]['answer_content'].tolist()
                if len(m_list) > 0:
                    prop3 = len(str(m_list[0]).split(','))
                    sale_amt3 += amt3 * prop3
            # 服务行业  销售模式  已删除
            # amt4, prop4 = get_answer(df, 'JYXX_SalesAnnual'), get_answer(df, 'JYXX_SalesProportion')
            # sale_amt4 = amt4 / prop4 if prop4 > 0 else amt4
            # 服务行业  店面
            # sale_amt5 = get_answer(df, 'JYXX_LastYear_Sale')
            sale_amt5 = get_answer(df, 'JYXX_NOS_LastYearSale')
            # 服务行业 结算方式
            # amt6, prop6 = get_answer(df, 'JYXX_Settlement_YearlyTurnover'), \
            #               get_answer(df, 'JYXX_Settlement_YearlyPercentage')
            amt6, prop6 = get_answer(df, 'JYXX_PM_YearBusinessVolume'), \
                          get_answer(df, 'JYXX_PM_BusinessVolumeProp')
            sale_amt6 = amt6 / prop6 if prop6 > 0 else amt6
            # 生产制造  业务类型
            # amt7, prop7 = get_answer(df, 'JYLS_DKR_YearSale'), get_answer(df, 'JYLS_DKR_YearSale_Money')
            amt7, prop7 = get_answer(df, 'JYXX_PM_YearBusinessVolume'), get_answer(df, 'JYXX_PM_BusinessVolumeProp')
            sale_amt7 = amt7 / prop7 if prop7 > 0 else amt7
            # 生产制造  产品分类
            # amt8, prop8 = get_answer(df, 'JYLS_DKR_Product_YearSale'), get_answer(df, 'JYLS_DKR_Product_YearProportion')
            amt8, prop8 = get_answer(df, 'JYXX_PT_YearBusinessVolume'), get_answer(df, 'JYXX_PT_BusinessVolumeProp')
            sale_amt8 = amt8 / prop8 if prop8 > 0 else amt8
            # 生产制造  大客户
            # amt9, prop9 = get_answer(df, 'JYLS_DKR_CusYearSale'), get_answer(df, 'JYLS_DKR_CusYear_Proportion')
            amt9, prop9 = get_answer(df, 'JYXX_LPC_YearBusinessVolume'), get_answer(df, 'JYXX_LPC_BusinessVolumeProp')
            sale_amt9 = amt9 / prop9 if prop9 > 0 else amt9
            # 工程行业  工程类型
            amt10, prop10 = get_answer(df, 'JYXX_PT_ProjectYearValue'), \
                            get_answer(df, 'JYXX_PT_ProjectValueProportion')
            sale_amt10 = amt10 / prop10 if prop10 > 0 else amt10

            sale_cnt = 0
            sale_amt = 0
            for x in [sale_amt1, sale_amt2, sale_amt3, sale_amt5,
                      sale_amt6, sale_amt7, sale_amt8, sale_amt9, sale_amt10]:
                if x > 0:
                    sale_cnt += 1
                    sale_amt += x
            sale_amt /= sale_cnt if sale_cnt > 0 else 1
            self.variables['weight_year_sale_amt'] = \
                (0.4 * this_year_sale_amt + 0.2 * last_year_sale_amt + 0.4 * sale_amt) / 10000

    def _sale_amt_var_dcbg(self, df):
        # 获取借款人cus_no
        cus_no = ""
        sale_end_month = df[df['cus_no'] == cus_no]['sale_end_month'].tolist()[0]
        net_profit_end_month = df[df['cus_no'] == cus_no]['net_profit_end_month'].tolist()[0]
        # 申请时月份数
        self.variables['sale_end_month'] = max(sale_end_month, net_profit_end_month)
        # 当年营业额
        this_year_sale_amt = df[df['cus_no'] == cus_no]['sale_total_current_month'].tolist()[0]
        self.variables['this_year_sale_amt'] = \
            this_year_sale_amt / sale_end_month * 12 if sale_end_month != 0 else this_year_sale_amt
        # 去年营业额
        last_year_sale_amt = df[df['cus_no'] == cus_no]['sale_total_last'].tolist()[0]
        self.variables['last_year_sale_amt'] = last_year_sale_amt
        # 前年营业额
        self.variables['before_last_year_sale_amt'] = df[df['cus_no'] == cus_no]['sale_total_before_last'].tolist()[0]
        # 4套行业问卷 所有的经营信息里的年销售额 算术平均
        self.variables['weight_year_sale_amt'] = \
            0.67 * this_year_sale_amt + 0.33 * last_year_sale_amt

    def _asset_var(self):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            # 公司不动产净值+个人不动产净值
            # self.variables['real_estate_net_worth'] = \
            #     get_answer(df, 'ZCXX_NetValueTenThousand') + get_answer(df, 'ZCXX_NetValueWan')
            real_estate_net_worth = get_answer(df, 'GRZCFL_GDZCFC_NetValue') + get_answer(df,
                                                                                          'GRZCFL_GDZCQC_NetValue') + \
                                    get_answer(df, 'GRZCFL_GDZCZJD_NetValue') + get_answer(df,
                                                                                           'GRZCFL_GDZCTD_NetValue') + \
                                    get_answer(df, 'QYZCFL_JYXGDZCTD_NetValue') + get_answer(df,
                                                                                             'QYZCFL_JYXGDZCCF_NetValue') + \
                                    get_answer(df, 'QYZCFL_JYXGDZCJXSB_NetValue') + get_answer(df,
                                                                                               'QYZCFL_JYXGDZCFC_NetValue') + \
                                    get_answer(df, 'QYZCFL_JYXGDZCCL_NetValue') + get_answer(df,
                                                                                             'QYZCFL_JYXGDZCQT_PresentValue')
            self.variables['real_estate_net_worth'] = real_estate_net_worth / 10000
            # 个人不动产价值+公司不动产价值
            real_estate_worth = get_answer(df, 'GRZCFL_GDZCFC_Value') + get_answer(df, 'GRZCFL_GDZCQC_PresentValue') + \
                                get_answer(df, 'GRZCFL_GDZCZJD_Value') + get_answer(df, 'GRZCFL_GDZCTD_Value') + \
                                get_answer(df, 'QYZCFL_JYXGDZCTD_Value') + get_answer(df, 'QYZCFL_JYXGDZCCF_Value') + \
                                get_answer(df, 'QYZCFL_JYXGDZCJXSB_PresentValue') + get_answer(df,
                                                                                               'QYZCFL_JYXGDZCFC_Value') + \
                                get_answer(df, 'QYZCFL_JYXGDZCCL_PresentValue') + get_answer(df,
                                                                                             'QYZCFL_JYXGDZCQT_Value')
            now = datetime.datetime.now()
            if self.base_type=="U_PERSONAL":
                age = now.year - int(self.id_card_no[6:10])
                if pd.to_datetime(self.id_card_no[6:14]) + offsets.DateOffset(months=age * 12) < now:
                    age -= 1
                self.variables['main_age'] = age
            elif self.base_type=="U_COMPANY":
                self.variables['main_age'] = 20

            # 个人名下资产总额+企业名下资产总额+结息日均+设备价值
            # for no in ['ZCXX_Total', 'ZCXX_LendMoney', 'ZCXX_NowPrepayment', 'ZCXX_TotalMoney',
            #            'ZCXX_WorthWan', 'ZCXX_ValueWan', 'ZCXX_Asset_Money']:
            #     asset_amt += get_answer(df, no)
            # for no in ['ZCXX_AccountsReceivable','ZCXX_BorrowedMoney','ZCXX_Prepayments','ZCXX_StockValue','','','']:
            #     pass
            # for no_list in [['ZCXX_AmountW', 'ZCXX_Mortgage'], ['ZCXX_Cost', 'ZCXX_Customer_Cost']]:
            #     mov_df = df[df['question_no'].isin(no_list)]
            #     cost_df = unstack_df(mov_df, 'question_no', 'answer_content', 'row_num')
            #     if cost_df.shape[0] > 0:
            #         cost_df[no_list[0]] = cost_df[no_list[0]].apply(
            #             lambda x: float(x) if pd.notna(x) and x != '' else 0)
            #         cost_df = cost_df[(cost_df[no_list[0]] != 0) & (~cost_df[no_list[-1]].isin(['null', '']))]
            #         if cost_df.shape[0] == 0:
            #             continue
            #         cost_df[no_list[-1]] = pd.to_datetime(cost_df[no_list[-1]])
            #         cost_df['interval_months'] = cost_df[no_list[-1]].apply(
            #             lambda x: (now.year - x.year) * 12 + now.month - x.month)
            #         cost_df['depre_value'] = cost_df.apply(
            #             lambda x: x[no_list[0]] * (1 - x['interval_months'] / 120), axis=1)
            #         asset_amt += cost_df['depre_value'].sum()
            # 总资产，个人+企业  4套行业
            asset_amt = get_answer(df, 'ZCXX_PersonalAssetsTotal') + get_answer(df, 'QYZCFL_CompanyAssetsTotal') + \
                        get_answer(df, 'LSJZXXX_AverageInterest')

            # 总负债
            # debt_amt = 0
            # for no in ['FZXX_Total', 'FZXX_Business_Advance', 'FZXX_Private_Money',
            #            'LSZX_Used_limit', 'LSZX_Overdraft_Balance', 'LSZX_Loan_Amount']:
            #     debt_amt += get_answer(df, no)
            # 应付账款+预收账款+私人欠款+sum(负债余额)+sum(其他应付金额)+
            # sum(贷记卡已用额度) (借款人+配偶)+
            # sum(准贷记卡透支余额) (借款人+配偶)+
            # sum(贷款余额) (借款人+配偶+主营企业)+
            # sum(对外担保余额)  (借款人+配偶+主营企业) +

            debt_amt = get_answer(df, 'FZXX_AccountsPayable') + \
                       get_answer(df, 'FZXX_AdvanceReceipt') + \
                       get_answer(df, 'FZXX_PrivateDebt') + \
                       get_answer(df, 'FZXX_LiabilityBalance') + \
                       get_answer(df, 'FZXX_OtherPayMoney') + \
                       get_answer(df, 'JKR_LSJZXXX_DebitCardUsedAmount') + \
                       get_answer(df, 'JKR_LSJZXXX_OverDraftAmount') + \
                       get_answer(df, 'JKR_LSJZXXX_LoanBalance') + \
                       get_answer(df, 'JKR_LSJZXXX_ExternalGuaranteeBalance') + \
                       get_answer(df, 'PO_LSJZXXX_DebitCardUsedAmount') + \
                       get_answer(df, 'PO_LSJZXXX_OverDraftAmount') + \
                       get_answer(df, 'PO_LSJZXXX_LoanBalance') + \
                       get_answer(df, 'PO_LSJZXXX_ExternalGuaranteeBalance') + \
                       get_answer(df, 'JKR_QY_LSJZXXX_LoanBalance') + \
                       get_answer(df, 'JKR_QY_LSJZXXX_ExternalGuaranteeBalance')

            self.variables['real_estate_prop'] = real_estate_worth / (asset_amt if asset_amt > 0 else 1)
            self.variables['asset_debt_ratio'] = debt_amt / (asset_amt if asset_amt > 0 else 1)
            self.variables['net_asset_amt'] = np.round((asset_amt - debt_amt) / 10000, 4)

    def _asset_var_dcbg(self, df_asset):
        # 公司不动产净值+个人不动产净值
        self.variables['real_estate_net_worth'] = df_asset['fixed_assets'].tolist()[0]
        # 个人不动产价值+公司不动产价值 调查报告没有
        real_estate_worth = 0
        now = datetime.datetime.now().date()
        age = now.year - int(self.id_card_no[6:10])
        if pd.to_datetime(self.id_card_no[6:14]) + offsets.DateOffset(months=age * 12) < now:
            age -= 1
        self.variables['main_age'] = age
        # 总资产
        asset_amt = df_asset['assets_total'].tolist()[0]
        # 总负债
        debt_amt = df_asset['debt_total'].tolist()[0]
        self.variables['real_estate_prop'] = real_estate_worth / (asset_amt if asset_amt > 0 else 1)
        self.variables['asset_debt_ratio'] = debt_amt / (asset_amt if asset_amt > 0 else 1)
        self.variables['net_asset_amt'] = asset_amt - debt_amt

    def _credit_var(self):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            # 近三个月征信查询次数
            # self.variables['loan_credit_query_3month_cnt'] = get_answer(df, 'LSZX_Month_CreditInquiry')
            self.variables['loan_credit_query_3month_cnt'] = get_answer(df, 'JKR_LSJZXXX_NumberOfCreditQuery')
            # 贷记卡授信总额+准贷记卡授信总额
            # total_limit = get_answer(df, 'LSZX_Total_Credit') + get_answer(df, 'LSZX_All_Credit')
            total_limit = get_answer(df, 'JKR_LSJZXXX_DebitCardAmount') + get_answer(df,
                                                                                     'JKR_LSJZXXX_TotalCreditAmount')
            # 贷记卡已用额度+准贷记卡透支余额+贷记卡最近六个月平均使用额度+准贷记卡最近六个月平均透支余额
            # used_rate = max(get_answer(df, 'LSZX_Used_limit') + get_answer(df, 'LSZX_Overdraft_Balance'),
            #                 get_answer(df, 'LSZX_AllUseQuota') + get_answer(df, 'LSZX_Month_OverdraftBalance')) / \
            #             (total_limit if total_limit > 0 else 1)
            used_rate = max(
                get_answer(df, 'JKR_LSJZXXX_DebitCardUsedAmount') + get_answer(df, 'JKR_LSJZXXX_OverDraftAmount'),
                get_answer(df, 'JKR_LSJZXXX_NearlySixMonthAmount') + get_answer(df, 'JKR_LSJZXXX_NearlySixMonthODA')) / \
                        (total_limit if total_limit > 0 else 1)
            self.variables['total_credit_used_rate'] = used_rate
            # 贷记卡最低还款张数
            # self.variables['credit_overdrawn_min_payed_cnt'] = get_answer(df, 'LSZX_MinimumRepayment')
            self.variables['credit_overdrawn_min_payed_cnt'] = get_answer(df, 'JKR_LSJZXXX_LowestCreditCount')
            # loan_df = df[
            #     (df['question_no'].isin(['LSZX_Loan_Amount', 'LSZX_Loan_Institutions', 'LSZX_Loan_Nature',
            #                              'LSZX_GuaranteeMode'])) &
            #     (df['answer_content'] != '抵质押')]

            # if loan_df.shape[0] > 0:
            #     loan_df = unstack_df(loan_df, 'question_no', 'answer_content', 'row_num')
            #     loan_df['LSZX_Loan_Amount'] = loan_df['LSZX_Loan_Amount'].apply(
            #         lambda x: float(x) if pd.notna(x) and x != '' else 0)
            #     bus_loan_org_cnt = loan_df[
            #         loan_df['LSZX_Loan_Nature'] == '经营贷']['LSZX_Loan_Institutions'].nunique()
            #     self.variables['unsettled_business_loan_org_avg'] = loan_df[
            #                                                             loan_df['LSZX_Loan_Nature'] == '经营贷'][
            #                                                             'LSZX_Loan_Amount'].sum() / bus_loan_org_cnt \
            #         if bus_loan_org_cnt > 0 else 0
            #     self.variables['unsettled_business_loan_org_cnt'] = bus_loan_org_cnt
            #     self.variables['unsettled_consume_loan_org_cnt'] = loan_df[
            #         loan_df['LSZX_Loan_Nature'] == '消费贷']['LSZX_Loan_Institutions'].nunique()

            loan_df = df[
                df['question_no'].isin(['JKR_LSJZXXX_LoanAmount', 'JKR_LSJZXXX_OrgNameOrCode', 'JKR_LSJZXXX_LoanNature',
                                        'JKR_LSJZXXX_GuaranteeNature'])]

            if loan_df.shape[0] > 0:
                loan_df = unstack_df(loan_df, 'question_no', 'answer_content', 'row_num')
                loan_df['JKR_LSJZXXX_LoanAmount'] = loan_df['JKR_LSJZXXX_LoanAmount'].apply(
                    lambda x: float(x) if pd.notna(x) and x != '' else 0)
                bus_loan_org_cnt = loan_df[(loan_df['JKR_LSJZXXX_LoanNature'] == '经营贷') &
                                           (~loan_df['JKR_LSJZXXX_GuaranteeNature'].isin(['抵押', '组合']))][
                    'JKR_LSJZXXX_OrgNameOrCode'].nunique()
                self.variables['unsettled_business_loan_org_avg'] = loan_df[
                                                                        (loan_df['JKR_LSJZXXX_LoanNature'] == '经营贷') &
                                                                        (~loan_df['JKR_LSJZXXX_GuaranteeNature'].isin(
                                                                            ['抵押', '组合']))][
                                                                        'JKR_LSJZXXX_LoanAmount'].sum() / bus_loan_org_cnt * 10000 \
                    if bus_loan_org_cnt > 0 else 0
                self.variables['unsettled_business_loan_org_cnt'] = bus_loan_org_cnt
                self.variables['unsettled_consume_loan_org_cnt'] = loan_df[
                    loan_df['JKR_LSJZXXX_LoanNature'] == '消费贷']['JKR_LSJZXXX_OrgNameOrCode'].nunique()

    def _credit_var_dcbg(self, df_credit, df_loan):
        # 获取借款人+配偶 cus_no_list
        cus_no_list = []
        # 近三个月征信查询次数
        self.variables['loan_credit_query_3month_cnt'] = \
            df_credit[df_credit['cus_no'].isin(cus_no_list)]['credit_query_count_3_m'].tolist()[0]
        # 贷记卡授信总额+准贷记卡授信总额
        total_limit = df_credit[df_credit['cus_no'].isin(cus_no_list)]['dc_total_credit_limit'].sum() + \
                      df_credit[df_credit['cus_no'].isin(cus_no_list)]['qdc_total_credit_limit'].sum()
        # 贷记卡已用额度+准贷记卡透支余额+贷记卡最近六个月平均使用额度+准贷记卡最近六个月平均透支余额
        used_rate = max(df_credit[df_credit['cus_no'].isin(cus_no_list)]['dc_used_credit_limit'].sum(),
                        df_credit[df_credit['cus_no'].isin(cus_no_list)]['qdc_overdraft_balance'].sum(),
                        df_credit[df_credit['cus_no'].isin(cus_no_list)]['dc_avg_credit_limit_6_m'].sum(),
                        df_credit[df_credit['cus_no'].isin(cus_no_list)]['qdc_avg_credit_limit_6_m'].sum())
        self.variables['total_credit_used_rate'] = used_rate
        # 贷记卡最低还款张数
        self.variables['credit_overdrawn_min_payed_cnt'] = df_credit[df_credit['cus_no'].isin(cus_no_list)][
            'dc_mini_repayment_count'].sum()
        #
        bus_loan_org_cnt = df_loan[(df_loan['loan_nature'] == '经营贷') & (~df_loan['guarantee_mode'].isin(['抵押', '组合']))][
            'loan_institutions'].nunique()
        self.variables['unsettled_business_loan_org_avg'] = df_loan[(df_loan['loan_nature'] == '经营贷') &
                                                                    (~df_loan['guarantee_mode'].isin(['抵押', '组合']))][
                                                                'loan_amount'].sum() / bus_loan_org_cnt if bus_loan_org_cnt > 0 else 0
        self.variables['unsettled_business_loan_org_cnt'] = bus_loan_org_cnt
        self.variables['unsettled_consume_loan_org_cnt'] = df_loan[df_loan['loan_nature'] == '消费贷']['loan_amount'].sum()

    def _guar_variables(self, num):
        df = self.df.copy()
        if df is not None and df.shape[0] > 0:
            # 担保人i客户编号
            question_no = num + '_BZRBF_GuarantorName'
            if df[df['question_no'] == question_no].shape[0]>0:
                cus_no = df[df['question_no'] == question_no]['answer_content'].tolist()[0]
                if pd.notna(cus_no) and cus_no != "":
                    # 判断担保人i 分层初筛报告是否有红色预警
                    final_result = "A"
                    sql_risk = '''
                        select final_result from risk_report_record where product_code = '03002' and request_status='DONE' and cus_no = %(cus_no)s order by id desc limit 1
                    '''
                    df_risk = sql_to_df(sql=sql_risk, params={"cus_no": cus_no})
                    if df_risk.shape[0]>0:
                        final_result = df_risk['final_result'].tolist()[0]
                    # 判断担保人i 征信报告是否有红色预警
                    if final_result == 'A':
                        sql_credit = '''
                            select final_result from risk_report_record where product_code = '07001' and request_status='DONE' and cus_no = %(cus_no)s order by id desc limit 1
                        '''
                        df_credit = sql_to_df(sql=sql_credit, params={"cus_no": cus_no})
                        if df_credit.shape[0]>0:
                            final_result = df_credit['final_result'].tolist()[0]
                    # 担保人i 是否纳入额度模型
                    guar_is_join_model = 0
                    if final_result == "A":
                        guar_is_join_model = 1
                    self.variables['guar_is_join_model_' + num] = guar_is_join_model
                    # 担保人i 纳入额度模型才加工指标
                    if guar_is_join_model == 1:
                        # 担保人是否有经营 经营性+非经营性
                        guar_has_manage = \
                            df[df['question_no'] == num + '_BZRBF_GuarantorHasManagement']['answer_content'].tolist()[0]
                        self.variables['gua_has_manage_' + num] = guar_has_manage
                        # 上年净利润金额 经营性
                        guar_last_year_net_profit = get_answer(df, num + '_JYXDBR_LastYearNetProfit')
                        self.variables['guar_last_year_net_profit_' + num] = guar_last_year_net_profit / 10000
                        # 不动产净值 经营性+非经营性
                        guar_real_estate_net_worth = get_answer(df, num + '_JYXDBR_GRZCFL_GDZCFC_NetValue') + get_answer(df,
                                                                                                                         num + '_JYXDBR_GRZCFL_GDZCTD_NetValue') + \
                                                     get_answer(df, num + '_JYXDBR_GRZCFL_GDZCZJD_NetValue') + get_answer(
                            df,
                            num + '_JYXDBR_GRZCFL_GDZCZQC_NetValue') + \
                                                     get_answer(df, num + '_JYXDBR_QYZCFL_JYXGDZCTD_NetValue') + get_answer(
                            df,
                            num + '_JYXDBR_QYZCFL_JYXGDZCCF_NetValue') + \
                                                     get_answer(df,
                                                                num + '_JYXDBR_QYZCFL_JYXGDZCJXSB_NetValue') + get_answer(
                            df,
                            num + '_JYXDBR_QYZCFL_JYXGDZCFC_NetValue') + \
                                                     get_answer(df, num + '_JYXDBR_QYZCFL_JYXGDZCCL_NetValue') + get_answer(
                            df,
                            num + '_JYXDBR_QYZCFL_JYXGDZCQT_PresentValue') + \
                                                     get_answer(df, num + '_FJYXDBR_GRZCFL_GDZCFC_NetValue') + get_answer(
                            df,
                            num + '_FJYXDBR_GRZCFL_GDZCTD_NetValue') + \
                                                     get_answer(df, num + '_FJYXDBR_GRZCFL_GDZCZJD_NetValue') + get_answer(
                            df,
                            num + '_FJYXDBR_GRZCFL_GDZCZQC_NetValue') + \
                                                     get_answer(df,
                                                                num + '_FJYXDBR_QYZCFL_JYXGDZCTD_NetValue') + get_answer(df,
                                                                                                                         num + '_FJYXDBR_QYZCFL_JYXGDZCCF_NetValue') + \
                                                     get_answer(df,
                                                                num + '_FJYXDBR_QYZCFL_JYXGDZCJXSB_NetValue') + get_answer(
                            df,
                            num + '_FJYXDBR_QYZCFL_JYXGDZCFC_NetValue') + \
                                                     get_answer(df,
                                                                num + '_FJYXDBR_QYZCFL_JYXGDZCCL_NetValue') + get_answer(df,
                                                                                                                         num + '_FJYXDBR_QYZCFL_JYXGDZCQT_PresentValue')
                        self.variables['guar_real_estate_net_worth_' + num] = guar_real_estate_net_worth / 10000
                        # 近6个月结息日均 经营性
                        # int1 = get_answer(df, 'JYXDBR_LSJZXXX_NearQuarterInterest')
                        # # 上一次季度结息
                        # int2 = get_answer(df, 'JYXDBR_LSJZXXX_LastQuarterInterest')
                        # int_cnt = (int1 > 0) + (int2 > 0)
                        # guar_interest_daily_amt = (int1 + int2) / int_cnt * 1333 if int_cnt > 0 else 0
                        self.variables['guar_interest_daily_amt_' + num] = get_answer(df,
                                                                                      num + '_JYXDBR_LSJZXXX_AverageInterest') / 10000
                        # 担保人年龄 经营性+非经营性
                        sql_cus = '''
                            select cert_code from cus_basic where cus_no = %(cus_no)s
                        '''
                        df_cus = sql_to_df(sql=sql_cus, params={"cus_no": cus_no})
                        if not df_cus.empty:
                            now = datetime.datetime.now()
                            age = now.year - int(df_cus['cert_code'].tolist()[0][6:10])
                            if pd.to_datetime(self.id_card_no[6:14]) + offsets.DateOffset(months=age * 12) < now:
                                age -= 1
                            guar_age = age
                            self.variables['guar_age_' + num] = guar_age

                        loan_df = df[
                            df['question_no'].isin(
                                [num + '_JYXDBR_LSJZXXX_LoanAmount', num + '_JYXDBR_LSJZXXX_OrgNameOrCode',
                                 num + '_JYXDBR_LSJZXXX_LoanNature',
                                 num + '_JYXDBR_LSJZXXX_GuaranteeNature'])]

                        if loan_df.shape[0] > 0:
                            loan_df = unstack_df(loan_df, 'question_no', 'answer_content', 'row_num')
                            loan_df[num + '_JYXDBR_LSJZXXX_LoanAmount'] = loan_df[num + '_JYXDBR_LSJZXXX_LoanAmount'].apply(
                                lambda x: float(x) if pd.notna(x) and x != '' else 0)
                            # 金融机构经营性贷款在贷机构家数（去除抵押贷和组合贷）
                            guar_unsettled_business_loan_org_cnt = \
                                loan_df[(loan_df[num + '_JYXDBR_LSJZXXX_LoanNature'] == '经营贷') &
                                        (~loan_df[num + '_JYXDBR_LSJZXXX_GuaranteeNature'].isin(
                                            ['抵押', '组合']))][
                                    num + '_JYXDBR_LSJZXXX_OrgNameOrCode'].nunique()
                            self.variables[
                                'guar_unsettled_business_loan_org_cnt_' + num] = guar_unsettled_business_loan_org_cnt
                            # 金融机构经营性贷款在贷机构户均
                            guar_unsettled_business_loan_org_avg = loan_df[
                                                                       (loan_df[
                                                                            num + '_JYXDBR_LSJZXXX_LoanNature'] == '经营贷') &
                                                                       (~loan_df[
                                                                           num + '_JYXDBR_LSJZXXX_GuaranteeNature'].isin(
                                                                           ['抵押', '组合']))][
                                                                       num + '_JYXDBR_LSJZXXX_LoanAmount'].sum() / guar_unsettled_business_loan_org_cnt \
                                if guar_unsettled_business_loan_org_cnt > 0 else 0
                            self.variables[
                                'guar_unsettled_business_loan_org_avg_' + num] = guar_unsettled_business_loan_org_avg / 10000

                            # 金融机构消费性贷款在贷机构家数（去除车贷、房贷）
                            guar_unsettled_consume_loan_org_cnt = loan_df[
                                loan_df[num + '_JYXDBR_LSJZXXX_LoanNature'] == '消费贷'][
                                num + '_JYXDBR_LSJZXXX_OrgNameOrCode'].nunique()
                            self.variables[
                                'guar_unsettled_consume_loan_org_cnt_' + num] = guar_unsettled_consume_loan_org_cnt

                        # 近3个月贷款审批+贷记卡审批查询次数 经营性+非经营性
                        guar_loan_credit_query_3month_cnt = get_answer(df,
                                                                       num + '_JYXDBR_LSJZXXX_NumberOfCreditQuery') + get_answer(
                            df, num + '_FJYXDBR_LSJZXXX_NumberOfCreditQuery')
                        self.variables['guar_loan_credit_query_3month_cnt_' + num] = guar_loan_credit_query_3month_cnt
                        # 贷记卡总透支率 经营性+非经营性
                        total_limit = get_answer(df, num + '_JYXDBR_LSJZXXX_DebitCardAmount') + \
                                      get_answer(df, num + '_FJYXDBR_LSJZXXX_DebitCardAmount') + \
                                      get_answer(df, num + '_JYXDBR_LSJZXXX_TotalCreditAmount') + \
                                      get_answer(df, num + '_FJYXDBR_LSJZXXX_TotalCreditAmount')
                        guar_total_credit_used_rate = max(get_answer(df, num + '_JYXDBR_LSJZXXX_DebitCardUsedAmount') +
                                                          get_answer(df, num + '_JYXDBR_LSJZXXX_DebitCardUsedAmount') +
                                                          get_answer(df, num + '_JYXDBR_LSJZXXX_OverDraftAmount') +
                                                          get_answer(df, num + '_FJYXDBR_LSJZXXX_OverDraftAmount'),
                                                          get_answer(df, num + '_JYXDBR_LSJZXXX_NearlySixMonthAmount') +
                                                          get_answer(df, num + '_FJYXDBR_LSJZXXX_NearlySixMonthAmount') +
                                                          get_answer(df, num + '_JYXDBR_LSJZXXX_NearlySixMonthODA') +
                                                          get_answer(df, num + '_FJYXDBR_LSJZXXX_NearlySixMonthODA')) / \
                                                      (total_limit if total_limit > 0 else 1)
                        self.variables['guar_total_credit_used_rate_' + num] = guar_total_credit_used_rate
                        # 贷记卡最低还款张数 经营性+非经营性
                        guar_credit_overdrawn_min_payed_cnt = get_answer(df, num + '_JYXDBR_LSJZXXX_LowestCreditCount') + \
                                                              get_answer(df, num + '_FJYXDBR_LSJZXXX_LowestCreditCount')
                        self.variables['guar_credit_overdrawn_min_payed_cnt_' + num] = guar_credit_overdrawn_min_payed_cnt
                        # 工作性质 非经营性
                        guar_work_type = df[df['question_no'] == num + '_FJYXDBR_NatureOfWork']['answer_content'].tolist()[
                            0]
                        self.variables['guar_work_type_' + num] = guar_work_type
                        # 上年度年收入
                        self.variables['guar_annual_income_' + num] = get_answer(df,
                                                                                 num + '_FJYXDBR_LastYearIncome') / 10000
                        loan_df_fjx = df[
                            df['question_no'].isin(
                                [num + '_FJYXDBR_LSJZXXX_LoanAmount', num + '_FJYXDBR_LSJZXXX_OrgNameOrCode',
                                 num + '_FJYXDBR_LSJZXXX_LoanNature',
                                 num + '_FJYXDBR_LSJZXXX_GuaranteeNature'])]
                        if loan_df_fjx.shape[0] > 0:
                            loan_df_fjx = unstack_df(loan_df_fjx, 'question_no', 'answer_content', 'row_num')
                            # 按揭房贷 非经营性
                            guar_house_loan = loan_df_fjx[loan_df_fjx[num + '_FJYXDBR_LSJZXXX_LoanNature'] == '房贷'][
                                num + '_FJYXDBR_LSJZXXX_LoanAmount'].sum()
                            self.variables['guar_house_loan_' + num] = float(guar_house_loan) / 10000
                            # 金融机构贷款在贷机构家数（去除车贷、房贷）  非经营性
                            guar_unsettled_loan_org_cnt = \
                                loan_df_fjx[~loan_df_fjx[num + '_FJYXDBR_LSJZXXX_LoanNature'].isin(['房贷', '车贷'])][
                                    num + '_FJYXDBR_LSJZXXX_OrgNameOrCode'].nunique()
                            self.variables['guar_unsettled_loan_org_cnt_' + num] = guar_unsettled_loan_org_cnt

    def transform(self):
        # 判断是哪个调查问卷还是业务提交阶段 暂时取消
        self.df = self._basic_df()
        # 营业额
        self._sale_amt_var()
        # 资产负债
        self._asset_var()
        # 征信
        self._credit_var()
        self._model_info()
        # 担保人额度模型指标，最多3个担保人
        self._guar_variables("T1")
        self._guar_variables("T2")
        self._guar_variables("T3")
        # quota_cal_type = self.full_msg.get('strategyParam').get('quotaCalType')
        # opera_no = self.full_msg.get('strategyParam').get('operaNo')
        # if quota_cal_type == 'SURVEY':

        # else:
        #     df, df_grt, df_asset, df_credit, df_loan = self._basic_df_by_dcbg()
        #     # 营业额
        #     self._sale_amt_var_dcbg(df)
        #     # 资产负债
        #     self._asset_var_dcbg(df_asset)
        #     # 征信
        #     self._credit_var_dcbg(df_credit, df_loan)
        #     self._model_info_dcbg(df)
        #     # 担保人额度模型指标
