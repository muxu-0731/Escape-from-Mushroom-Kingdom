__author__ = 'justinarmstrong'

from . import setup,tools
from .states import main_menu,load_screen,level1,prep_screen,result_screen,controls_screen,level_select_screen
from . import constants as c


def main():
    """Add states to control here."""
    run_it = tools.Control(setup.ORIGINAL_CAPTION)
    state_dict = {c.MAIN_MENU: main_menu.Menu(),
                  c.LOAD_SCREEN: load_screen.LoadScreen(),
                  c.TIME_OUT: load_screen.TimeOut(),
                  c.GAME_OVER: load_screen.GameOver(),
                  c.LEVEL1: level1.Level1(),
                  c.PREP_SCREEN: prep_screen.PrepState(),
                  c.RESULT_SCREEN: result_screen.ResultState(),
                  c.CONTROLS_SCREEN: controls_screen.ControlsState(),
                  c.LEVEL_SELECT: level_select_screen.LevelSelectState()}

    run_it.setup_states(state_dict, c.MAIN_MENU)
    run_it.main()



