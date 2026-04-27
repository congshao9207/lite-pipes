# -*- coding: utf-8 -*-
import importlib

from exceptions import ServerException
from logger.logger_util import LoggerUtil
from mapping.tranformer import Transformer, fix_cannot_to_json
from product.p_config import product_code_view_dict

# from app import logger

logger = LoggerUtil().logger(__name__)

# 标识决策引擎交互完成。
STRATEGE_DONE = 'fffff'


def _get_codes_by_product_code(product_code):
    if product_code in product_code_view_dict.keys():
        return product_code_view_dict.get(product_code)
    else:
        return []


def translate_for_report_detail(product_code, user_name=None, id_card_no=None, phone=None, user_type=None,
                                base_type=None, origin_data=None, data_repository=None):
    """
    处理后的结果作为决策需要的变量。
    :return: 一个dict对象包含产品所需要的变量
    """

    variables = {}
    # 如果data_repository不为空，则由该函数的调用方释放
    no_data_repository = data_repository is None
    cached_data = {} if no_data_repository else data_repository
    try:
        codes = _get_codes_by_product_code(product_code)
        for c in codes:
            trans = get_transformer(c)
            trans_result = trans.run(user_name=user_name,
                                     id_card_no=id_card_no,
                                     phone=phone,
                                     user_type=user_type,
                                     base_type=base_type,
                                     origin_data=origin_data,
                                     cached_data=cached_data
                                     )
            variables.update(trans_result['variables'])

    except Exception as err:
        logger.error(">>> translate error: " + str(err))
        if no_data_repository:
            cached_data.clear()
        raise ServerException(code=500, description=str(err))

    if no_data_repository:
        cached_data.clear()
    if len(variables) > 0:
        fix_cannot_to_json(variables)
    return {
        'variables': variables
    }


def get_transformer(code) -> Transformer:
    """
    根据code构建对应的转换对象
    :param code:
    :return:
    """
    try:
        model = importlib.import_module("view.v" + str(code))
        api_class = getattr(model, "V" + str(code))
        api_instance = api_class()
        return api_instance
    except ModuleNotFoundError as err:
        logger.error(str(err))
        return Transformer()
