# PuppyPi MCP 技能
核心工具：`puppy_run_action`、`puppy_move`、`puppy_set_pose`、`puppy_go_home`、`puppy_speak`、`puppy_express_emotion`、`puppy_get_status`。
动作名：`stand`、`sit`、`lie_down`、`shake_hands`、`bow`、`nod`、`wave`、`boxing`、`push-up01`、`moonwalk`、`kick_ball_left`、`kick_ball_right`。先用 `puppy_get_status`，移动采用短时参数并准备停止；情绪提示：开心用 `wave`/`stand`，欢迎用 `bow`，困倦用 `lie_down`，鼓励用 `shake_hands`，兴奋舞蹈用 `moonwalk`，均需确认环境安全。
视觉：`puppy_enroll_face`（name、role、notes、sample_text）、`puppy_recognize_person`、`puppy_list_people`。
音频：`puppy_list_songs`、`puppy_play_song`、`puppy_stop_song`、`puppy_sing_and_dance`（歌曲和动作）。`puppy_reload` 刷新面孔、歌曲及插件，可选 `pull_git`。
