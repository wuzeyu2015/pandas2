"""Common 包 — 股票名称查询（带缓存）"""
import akshare as ak

_NAME_CACHE = {}
_NAME_CACHE_TRIED = False


def get_stock_name(code):
    """获取股票中文名称（缓存）"""
    global _NAME_CACHE, _NAME_CACHE_TRIED
    if not _NAME_CACHE_TRIED:
        try:
            df = ak.stock_info_a_code_name()
            for _, r in df.iterrows():
                _NAME_CACHE[str(r['code'])] = r['name']
        except Exception:
            try:
                df_sh = ak.stock_info_sh_name_code()
                for _, r in df_sh.iterrows():
                    _NAME_CACHE[str(r['证券代码'])] = r['证券简称']
                df_sz = ak.stock_info_sz_name_code()
                for _, r in df_sz.iterrows():
                    _NAME_CACHE[str(r['A股代码'])] = r['A股简称']
            except Exception:
                pass
        _NAME_CACHE_TRIED = True
    sym = code.split('.')[0]
    return _NAME_CACHE.get(sym, '')
