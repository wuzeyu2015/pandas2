"""Common 包 — 股票代码格式转换"""

def _to_jqcode(code):
    """统一转 JQData 格式 (XSHG/XSHE)"""
    if '.' in code:
        sym, suffix = code.split('.')
        suffix = suffix.upper()
        if suffix in ('SH', 'XSHG'):
            return f"{sym}.XSHG"
        elif suffix in ('SZ', 'XSHE'):
            return f"{sym}.XSHE"
        return code
    if code.startswith('6'):
        return f"{code}.XSHG"
    elif code.startswith(('sz', 'sh')):
        clean = code[2:]
        return f"{clean}.XSHG" if clean.startswith('6') else f"{clean}.XSHE"
    else:
        return f"{code}.XSHE"


def _to_akcode(code):
    """统一转 AKShare 格式 (sh600519/sz000001)"""
    sym = code.split('.')[0]
    if code.startswith(('6', '9', '688')) or '.SH' in code or '.XSHG' in code:
        return f"sh{sym}"
    return f"sz{sym}"
