#!/usr/bin/env python

"""
This is an attempt to recreate the first level of
Super Mario Bros for the NES.
"""

import os
import sys

# 锁定工作目录为当前入口脚本所在目录，确保相对路径 resources/ 与中文路径下资源正常加载
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import pygame as pg
from data.main import main
import cProfile


if __name__=='__main__':
    main()
    pg.quit()
    sys.exit()