// 各プリセットを書き出して時間も測る。元の DSP（-DORIG）と高速版の出力差を比べるためのもの
#include "AmpEngine.h"
#include <cstdio>
#include <thread>
int main(int,char**v){ FILE*f=fopen(v[1],"wb"); const int B=64,N=48000*2;
 for(double amp:{0.15,2e-5}) for(int p=0;p<5;++p){ auto e=std::make_unique<AmpEngine>();
  if(p){e->amp=ampThrash;e->thrashVoice=presets[p-1].voice;for(int i=0;i<numParams;++i)e->params[ampThrash][i]=presets[p-1].knobs[i];}
#ifdef NEWENGINE
  e->cabinet = p ? ampThrash : ampClean; e->echoLevel = p == 4 ? 4.0f : 0.0f;
#endif
  e->prepare(48000,B);std::vector<float>x(B),l(B),r(B);
  for(int i=0;i<200;++i){e->process(x.data(),l.data(),r.data(),B);std::this_thread::sleep_for(std::chrono::milliseconds(1));}
  double us=0;juce::Random rnd(7);
  for(int n=0;n<N;n+=B){for(int i=0;i<B;++i){double t=(n+i)/48000.0,q=std::fmod(t,0.5),s=0;for(int h=1;h<9;++h)s+=std::sin(2*M_PI*110*h*t)/h*std::exp(-q*(2+h));x[i]=(float)(amp*s+2e-5*(rnd.nextFloat()-0.5));}
   auto a=std::chrono::steady_clock::now();e->process(x.data(),l.data(),r.data(),B);us+=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-a).count();fwrite(l.data(),4,B,f);}
  printf("amp %g voice %d load %.1f%%\n",amp,p,us/(N/0.048)*100);} }
