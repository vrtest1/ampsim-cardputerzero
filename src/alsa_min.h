#pragma once
// Mac でのクロスビルド用。使う ALSA 関数だけを宣言する（実機の libasound.so.2 とリンク）
extern "C" {
typedef struct _snd_pcm snd_pcm_t; typedef struct _hw snd_pcm_hw_params_t; typedef struct _sw snd_pcm_sw_params_t;
typedef unsigned long uframes; typedef long sframes;
int snd_pcm_open(snd_pcm_t**, const char*, int, int); int snd_pcm_close(snd_pcm_t*);
int snd_pcm_hw_params_malloc(snd_pcm_hw_params_t**); void snd_pcm_hw_params_free(snd_pcm_hw_params_t*);
int snd_pcm_hw_params_any(snd_pcm_t*, snd_pcm_hw_params_t*);
int snd_pcm_hw_params_set_access(snd_pcm_t*, snd_pcm_hw_params_t*, int);
int snd_pcm_hw_params_set_format(snd_pcm_t*, snd_pcm_hw_params_t*, int);
int snd_pcm_hw_params_set_channels(snd_pcm_t*, snd_pcm_hw_params_t*, unsigned);
int snd_pcm_hw_params_set_rate(snd_pcm_t*, snd_pcm_hw_params_t*, unsigned, int);
int snd_pcm_hw_params_test_format(snd_pcm_t*, snd_pcm_hw_params_t*, int);
int snd_pcm_hw_params_set_channels_near(snd_pcm_t*, snd_pcm_hw_params_t*, unsigned*);
int snd_pcm_hw_params_set_period_size_near(snd_pcm_t*, snd_pcm_hw_params_t*, uframes*, int*);
int snd_pcm_hw_params_set_buffer_size_near(snd_pcm_t*, snd_pcm_hw_params_t*, uframes*);
int snd_pcm_sw_params_set_avail_min(snd_pcm_t*, snd_pcm_sw_params_t*, uframes);
int snd_pcm_hw_params(snd_pcm_t*, snd_pcm_hw_params_t*);
int snd_pcm_sw_params_malloc(snd_pcm_sw_params_t**); void snd_pcm_sw_params_free(snd_pcm_sw_params_t*);
int snd_pcm_sw_params_current(snd_pcm_t*, snd_pcm_sw_params_t*);
int snd_pcm_sw_params_get_boundary(const snd_pcm_sw_params_t*, uframes*);
int snd_pcm_sw_params_set_start_threshold(snd_pcm_t*, snd_pcm_sw_params_t*, uframes);
int snd_pcm_sw_params_set_stop_threshold(snd_pcm_t*, snd_pcm_sw_params_t*, uframes);
int snd_pcm_sw_params_set_silence_threshold(snd_pcm_t*, snd_pcm_sw_params_t*, uframes);
int snd_pcm_sw_params_set_silence_size(snd_pcm_t*, snd_pcm_sw_params_t*, uframes);
int snd_pcm_sw_params(snd_pcm_t*, snd_pcm_sw_params_t*);
int snd_pcm_prepare(snd_pcm_t*); int snd_pcm_start(snd_pcm_t*); int snd_pcm_drop(snd_pcm_t*);
int snd_pcm_wait(snd_pcm_t*, int); sframes snd_pcm_avail(snd_pcm_t*); sframes snd_pcm_forward(snd_pcm_t*, uframes);
sframes snd_pcm_readi(snd_pcm_t*, void*, uframes); sframes snd_pcm_writei(snd_pcm_t*, const void*, uframes);
const char* snd_strerror(int);
}
