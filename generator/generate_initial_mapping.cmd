set PYTHONPATH=.\clang
python generate_initial_cindex_mapping.py > raylib_cindex_mapping.json.raw
python generate_initial_define_mapping.py > raylib_define_mapping.json.raw
python refine_mapping.py
