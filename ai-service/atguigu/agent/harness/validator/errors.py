class ValidatedAgentOutputError(ValueError):
    """
    1. 纠错重试只认这个异常对象
    2. 重试才有意义，代表的是 LLM 出现幻觉，就可以让 LLM 再重试修复一次
    """
    pass
