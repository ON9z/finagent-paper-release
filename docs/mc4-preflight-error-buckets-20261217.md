# 生成输出错误分桶（2026-12-17；口径：格式/结构/截断，不是内容正确率）
注意：`json.loads` 成功≠schema/语义正确；`hit_max_new`=截断/上限；`has_13_dims` 只查 dims 键齐，不查内容。

## calib30_schema (_calib30_pit_outputs_raw.jsonl)
- **adapter_b**: n=30, empty=0, hit_max_new=8, json_ok_after_fence_or_balanced=18, strict_json_ok=18, has_13_dims=4, weights/prior_sum100=0, has_S1_S11=1, parse={'ok': 18, 'parse_fail': 12}
- **base**: n=30, empty=0, hit_max_new=3, json_ok_after_fence_or_balanced=27, strict_json_ok=9, has_13_dims=9, weights/prior_sum100=3, has_S1_S11=0, parse={'parse_fail': 3, 'fence_stripped_ok': 18, 'ok': 9}

## val30_schema (_val30_pit_outputs_raw.jsonl)
- **adapter_b**: n=30, empty=0, hit_max_new=11, json_ok_after_fence_or_balanced=17, strict_json_ok=17, has_13_dims=3, weights/prior_sum100=0, has_S1_S11=0, parse={'parse_fail': 13, 'ok': 17}
- **base**: n=30, empty=0, hit_max_new=3, json_ok_after_fence_or_balanced=27, strict_json_ok=13, has_13_dims=9, weights/prior_sum100=3, has_S1_S11=3, parse={'ok': 13, 'parse_fail': 3, 'fence_stripped_ok': 11, 'balanced_obj_ok': 3}

## calib30_cot (_calib30_pit_outputs_cot_raw.jsonl)
- **adapter_b**: n=30, empty=0, hit_max_new=16, json_ok_after_fence_or_balanced=14, strict_json_ok=4, has_13_dims=0, weights/prior_sum100=0, has_S1_S11=4, parse={'parse_fail': 16, 'ok': 4, 'fence_stripped_ok': 8, 'balanced_obj_ok': 2}
- **base**: n=30, empty=0, hit_max_new=3, json_ok_after_fence_or_balanced=27, strict_json_ok=9, has_13_dims=9, weights/prior_sum100=3, has_S1_S11=0, parse={'parse_fail': 3, 'fence_stripped_ok': 18, 'ok': 9}

## val30_cot (_val30_pit_outputs_cot_raw.jsonl)
- **adapter_b**: n=30, empty=0, hit_max_new=18, json_ok_after_fence_or_balanced=11, strict_json_ok=3, has_13_dims=0, weights/prior_sum100=0, has_S1_S11=5, parse={'parse_fail': 19, 'ok': 3, 'fence_stripped_ok': 7, 'balanced_obj_ok': 1}
- **base**: n=30, empty=0, hit_max_new=3, json_ok_after_fence_or_balanced=27, strict_json_ok=13, has_13_dims=9, weights/prior_sum100=3, has_S1_S11=3, parse={'ok': 13, 'parse_fail': 3, 'fence_stripped_ok': 11, 'balanced_obj_ok': 3}

## blind135_schema (_v3_blind135_pit_outputs_schema_raw.jsonl)
- **adapter_b**: n=135, empty=0, hit_max_new=28, json_ok_after_fence_or_balanced=74, strict_json_ok=72, has_13_dims=17, weights/prior_sum100=0, has_S1_S11=6, parse={'parse_fail': 61, 'ok': 72, 'balanced_obj_ok': 2}
- **base**: n=135, empty=0, hit_max_new=5, json_ok_after_fence_or_balanced=130, strict_json_ok=57, has_13_dims=49, weights/prior_sum100=17, has_S1_S11=7, parse={'parse_fail': 5, 'fence_stripped_ok': 65, 'ok': 57, 'balanced_obj_ok': 8}
