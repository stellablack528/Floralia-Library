"""Cultural scope and text exclusions for Floralia."""

import re
from unicodedata import normalize


REGIONS = {"chinese", "western"}
OUTSIDE_SCOPE = re.compile(
    r"\b(?:basho|bashō|buson|issa|shiki|haiku|senryu|waka|renga|hanakotoba|japanese|"
    r"murasaki shikibu|sei shōnagon|sei shonagon|genji monogatari)\b|"
    r"俳句|花言葉|花言叶|源氏物語|源氏物语|松尾芭蕉|与謝蕪村|与谢芜村|小林一茶|"
    r"(?<![\u3400-\u9fff])和歌(?![\u3400-\u9fff])|"
    r"日本(?:和歌|花語|花语|文學|文学|文化|植物志)|[\u3041-\u3096\u30a1-\u30fa]",
    re.IGNORECASE,
)


def outside_scope(*texts):
    return any(OUTSIDE_SCOPE.search(normalize("NFKC", text)) for text in texts if isinstance(text, str))


CHINESE_CREATORS = {
    "苏轼", "林逋", "崔月姣", "陶渊明", "周敦颐", "杨万里", "八大山人（朱耷）",
    "李清照", "刘禹锡", "李白", "联合国粮农组织", "杜甫", "刘克庄", "《诗经》佚名",
    "屈大均", "杜牧", "李时珍", "李时珍（古籍转录）", "吴其濬",
}


def curated_region(record):
    region = record.get("culture_region")
    if region is None:
        region = "chinese" if record.get("creator") in CHINESE_CREATORS else "western"
        if record.get("creator") == "Wellcome Collection" and record.get("kind") == "用物史":
            region = "chinese"
    if region not in REGIONS:
        raise ValueError(f"Invalid culture region: {region}")
    return region
