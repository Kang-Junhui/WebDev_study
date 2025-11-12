from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    """딕셔너리에서 키로 값 가져오기"""
    if dictionary is None:
        return ''
    return dictionary.get(key, '')

@register.filter
def scale_range(min_val, max_val):
    """선형 배율 범위 생성 (min_val부터 max_val까지)"""
    try:
        return list(range(int(min_val), int(max_val) + 1))
    except (ValueError, TypeError):
        return list(range(1, 6))  # 기본값 1-5
