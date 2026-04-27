from util.mysql_reader import sql_to_df
from mapping.tranformer import Transformer, get_answer, unstack_df, get_loan_balance
import pandas as pd
import datetime
import json
import numpy as np


class T00001(Transformer):
    """
    调查问卷规则指标清洗，只跑一次
    """

    def __init__(self):
        super().__init__()
        self.variables = {
            "business_operation_years": 0,
            "asset_debt_ratio": 1.,
            "asset_amt": 0,  # 总资产
            "debt_amt": 0,  # 总负债
            "rel_repay_debt_amt": 0,  # 对外担保负债金额
            "net_asset_amt": 0,  # 净资产
            "if_house": 0,  # 有无房产
            "sale_loan_ratio": 1,  # 销贷比
            "sale_amt_last_year": 0,  # 上年销售总额

            # 调查报告拦截指标
            "asset_debt_ratio_report": 1,  # 资产负债率
            "rel_repay_debt_amt_report": 0,  # 对外担保负债金额
            "sale_loan_ratio_report": 1  # 销贷比
        }

    def _basic_df(self):
        sql = """select * from iqp_survey_answer where survey_no = %(survey_no)s"""
        df = sql_to_df(sql, params={'survey_no': self.survey_no})
        return df

    def _survey_info(self):
        df = self._basic_df()
        if df.shape[0] > 0:
            # 经营年限
            self.variables['business_operation_years'] = get_answer(df, 'JYLS_BusinessYears')
            # 资产负债率    JYXX_EquipmentCost   生成制造独有  设备价值
            # 个人名下资产总额+企业名下资产总额+结息日均+设备价值
            # asset_amt = 0
            asset_amt = get_answer(df, 'ZCXX_PersonalAssetsTotal') + get_answer(df, 'QYZCFL_CompanyAssetsTotal') + \
                        get_answer(df, 'JYXX_EquipmentCost') + get_answer(df, 'LSJZXXX_AverageInterest')
            self.variables['asset_amt'] = asset_amt

           # 消贷比总负债=借款人+配偶的征信负债（贷记卡已用额度，对外担保余额，
            # 贷款余额(去除车贷和房贷)，准贷记卡透支余额）
            debt_amt = get_answer(df, 'JKR_LSJZXXX_DebitCardUsedAmount') + \
                       get_answer(df, 'JKR_LSJZXXX_OverDraftAmount') + \
                       get_loan_balance(df,'JKR_LSJZXXX_LoanNature','JKR_LSJZXXX_LoanBalance') + \
                       get_answer(df, 'JKR_LSJZXXX_ExternalGuaranteeBalance') + \
                       get_answer(df, 'PO_LSJZXXX_DebitCardUsedAmount') + \
                       get_answer(df, 'PO_LSJZXXX_OverDraftAmount') + \
                       get_loan_balance(df,'PO_LSJZXXX_LoanNature', 'PO_LSJZXXX_LoanBalance') + \
                       get_answer(df, 'PO_LSJZXXX_ExternalGuaranteeBalance') + \
                       get_loan_balance(df, 'JKR_QY_LSJZXXX_LoanNature','JKR_QY_LSJZXXX_LoanBalance') + \
                       get_answer(df, 'JKR_QY_LSJZXXX_ExternalGuaranteeBalance')
            self.variables['debt_amt'] = debt_amt

            #净资产  总负债计算逻辑
            debt_amt1 = get_answer(df, 'FZXX_AccountsPayable') + \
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

            self.variables['net_asset_amt'] = np.round((asset_amt - debt_amt1) / 10000, 4)
            self.variables['asset_debt_ratio'] = debt_amt1 / (asset_amt if asset_amt > 0 else 1)

            # 对外担保负债金额
            rel_repay_debt_amt = get_answer(df, 'LSJZXXX_ExternalGuaranteeAmount')
            self.variables['rel_repay_debt_amt'] = rel_repay_debt_amt / 10000

            # 有无房产 个人名下房产总额:ZCXX_PersonalHouse
            house_value = get_answer(df, 'ZCXX_PersonalHouse')
            self.variables['if_house'] = 1 if house_value > 0 else 0

            # 上年销售总额
            sale_amt_last_year = get_answer(df, 'NGCLXX_LastYearSale') + get_answer(df, 'JYYYEJCBXX_LastYearSale') + \
                                 get_answer(df, 'JYYYEXX_LastYearSale')
            self.variables['sale_amt_last_year'] = sale_amt_last_year

            # 销贷比
            self.variables['sale_loan_ratio'] = debt_amt / sale_amt_last_year if sale_amt_last_year > 0 else 1

    # # 调查报告数据
    # def _report_df(self):
    #     sql = """
    #
    #     """
    #     df = sql_to_df(sql, params={'survey_no': self.survey_no})
    #     return df
    #
    # # 调查报告拦截指标
    # def _survey_report(self):
    #     df = self._report_df()
    #     # 资产合计
    #     self.variables['asset_amt_report']=get_answer(df,'')

    def transform(self):
        self._survey_info()
