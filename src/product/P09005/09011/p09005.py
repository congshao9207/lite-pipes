import json
import traceback

import requests
from flask import request
from jsonpath import jsonpath

from config import STRATEGY_URL
from exceptions import ServerException
from logger.logger_util import LoggerUtil
from mapping.mapper import translate_for_strategy
from mapping.t00000 import T00000
from mapping.utils.np_encoder import NpEncoder
from product.generate import Generate
from product.p_utils import _build_request, score_to_int, _get_biz_types, _relation_risk_subject
from service.base_type_service_v2 import BaseTypeServiceV2
from util.type_converter import format_var
from view.mapper_detail import STRATEGE_DONE, translate_for_report_detail

logger = LoggerUtil().logger(__name__)


class P09005(Generate):
    def __init__(self) -> None:
        super().__init__()
        self.response: {}


    def strategy_process(self):
        # 获取请求参数
        try:
            json_data = request.get_json()
            strategy_param = json_data.get('strategyParam')
            req_no = strategy_param.get('reqNo')
            product_code = strategy_param.get('productCode')
            biz_product_code=strategy_param.get('bizProductCode')
            loan_create_date = strategy_param.get('loanCreateDate')
            query_data_array = strategy_param.get('queryData')
            # 遍历query_data_array调用strategy
            index = -1
            count = len(query_data_array)
            variable={}
            # 每个主体循环执行额度模型前置拦截
            for data in query_data_array:
                if data['relation']=='MAIN':
                    logger.info("loop %s index %d//%d begin", req_no, index, count)
                    resp= self._strategy_hand(json_data, data, biz_product_code, req_no)
                    for key,value in resp.items():
                        if key not in variable:
                            variable[key]=value
            self.response = {"response":variable}
        except Exception as err:
            logger.error(traceback.format_exc())
            raise ServerException(description=str(err))

    def _strategy_hand(self, json_data, data, biz_product_code, req_no):
        user_name = data.get('name')
        id_card_no = data.get('idno')
        phone = data.get('phone')
        user_type = data.get('userType')
        base_type = data.get('baseType')
        biz_types = ["00001"]
        # biz_types.append('00000')

        variables, out_decision_code = translate_for_strategy(biz_product_code, biz_types, user_name, id_card_no, phone,
                                                              user_type, base_type, self.df_client, data,
                                                              full_msg=json_data)

        return variables


