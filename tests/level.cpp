// 画面側の全部の音について、音量（弱く・強く弾いたとき）と歪みの目安を測る（Mac で動く）
#include "AmpEngine.h"
#include <cstdio>
#include <thread>
struct S{const char*n;float v[15];}; static const S all[]={
#include "../build/sounds.inc"
};
int main(){ for(auto&s:all){ printf("%-7s",s.n); for(double amp:{0.03,0.15}){ auto e=std::make_unique<AmpEngine>(); int v=(int)s.v[8]; if(v)e->thrashVoice=v; e->amp=v?1:0; e->cabinet=(int)s.v[9]; e->boost=s.v[10]; e->boostBand=(int)s.v[11]; e->echoLevel=s.v[12]; e->echoMs=s.v[13]; e->echoRepeat=s.v[14]; for(int p=0;p<8;++p)e->params[v?1:0][p]=s.v[p]; const int B=64; e->prepare(48000,B); std::vector<float>x(B),l(B),r(B); for(int i=0;i<150;++i){e->process(x.data(),l.data(),r.data(),B);std::this_thread::sleep_for(std::chrono::milliseconds(1));}
 double q=0,pk=0; int n=48000*3; for(int k=0;k<n;k+=B){for(int i=0;i<B;++i){double t=(k+i)/48000.0,u=std::fmod(t,.5),y=0; for(double f:{110.,164.8,220.})for(int h=1;h<9;++h)y+=std::sin(2*M_PI*f*h*t)/h*std::exp(-u*(2+h))/2; x[i]=(float)(amp*y);} e->process(x.data(),l.data(),r.data(),B); for(float y:l){q+=y*y;pk=std::max(pk,(double)std::abs(y));}} printf("  %s rms %6.1f peak %5.1f",amp<.1?"soft":"hard",10*std::log10(q/n),20*std::log10(pk)); } puts(""); } }
