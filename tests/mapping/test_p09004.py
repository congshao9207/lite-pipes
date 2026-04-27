from mapping.t00001 import T00001
from mapping.t00002 import T00002
from mapping.t00003 import T00003
from mapping.t00004 import T00004


survey_no = 'SUR739511744188313600'
id_card_no = '341221197206164881'
base_type = 'U_PERSONAL'


def test_t00001():
    t = T00001()
    t.survey_no = survey_no
    t.id_card_no = id_card_no
    t.base_type = base_type
    t.transform()
    print(t.variables)


def test_t00002():
    t = T00002()
    t.survey_no = survey_no
    t.id_card_no = id_card_no
    t.base_type = base_type
    t.transform()
    print(t.variables)


def test_t00003():
    t = T00003()
    t.survey_no = survey_no
    t.id_card_no = id_card_no
    t.base_type = base_type
    t.transform()
    print(t.variables)




def test_t00004():
    for i in ['SUR766767215341137920',
'SUR766779955724087296',
'SUR766803094172528640',
'SUR766850930918486016',
'SUR766998073440399360',
'SUR767000518061125632',
'SUR767060444372463616',
'SUR767066314099585024',
'SUR767068708099256320',
'SUR767075934553698304',
'SUR767077770337644544',
'SUR767088164431130624',
'SUR767090351781638144',
'SUR767351237226196992',
'SUR767363682632134656',
'SUR767384982830379008',
'SUR767423119673716736',
'SUR767448205231321088',
'SUR767456800299741184',
'SUR767475966670991360',
'SUR767715598448914432',
'SUR767788607608123392',
'SUR767790229226713088',
'SUR767794924011843584',
'SUR767797783847694336',
'SUR767798409197449216']:

        t = T00004()
        t.survey_no = i
        t.id_card_no = id_card_no
        t.base_type = base_type
        t.df = t._basic_df()
        t.dic_df = t._dic_df()
        t.choice_industry()
        print(t.variables)