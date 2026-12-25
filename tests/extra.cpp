// 追加した項目の動作: ブーストの帯域、エコーの間隔と繰り返し、どんな組み合わせでも暴れないこと、負荷
#include "AmpEngine.h"
#include <cstdio>
#include <thread>
int bad=0; void ck(const char*n,bool ok,double v){printf("%s %s %.3f\n",ok?"PASS":"FAIL",n,v);bad+=!ok;}
int main(){ dsp::TapeEcho t; t.prepare(48000,.3); t.set(24000,.28,true); int first=-1; double p1=0,p2=0; for(int i=0;i<80000;++i){double y=t.process(i==0?1.0:0.0); if(first<0&&std::abs(y)>1e-3)first=i; if(i<47000)p1=std::max(p1,std::abs(y)); else p2=std::max(p2,std::abs(y));} ck("echo delay 500ms (samples)",first>=24000&&first<24040,first); ck("echo repeat ratio",p2/p1>.1&&p2/p1<.3,p2/p1);
 t.set(9600,.7,false); double pk=0; for(int i=0;i<200000;++i)pk=std::max(pk,std::abs(t.process(.3*std::sin(i*.05)))); ck("glide settles",t.delay==9600,t.delay); ck("max repeat bounded",pk<1.5,pk);
 juce::Random r(5); double worst=0,cpu=0; bool fin=true; auto e=std::make_unique<AmpEngine>(); const int B=64; e->prepare(48000,B); std::vector<float>x(B),l(B),o(B); std::this_thread::sleep_for(std::chrono::milliseconds(300));
 for(int c=0;c<40;++c){ int v=r.nextInt(5); e->thrashVoice=std::max(1,v); e->amp=v?1:0; e->cabinet=r.nextInt(2); e->boost=r.nextInt(3)*5.f; e->boostBand=r.nextInt(3); e->echoLevel=r.nextInt(3)*5.f; e->echoMs=50.f+r.nextInt(730); e->echoRepeat=r.nextInt(11); for(int a=0;a<2;++a)for(int p=0;p<numParams;++p)e->params[a][p]=r.nextInt(3)*5.f; double us=0; int n=300;
  for(int k=0;k<n;++k){for(int i=0;i<B;++i)x[i]=(float)(.5*std::sin((k*B+i)*.02)+.2*std::sin((k*B+i)*.071)); auto s=std::chrono::steady_clock::now(); e->process(x.data(),l.data(),o.data(),B); us+=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-s).count(); for(float y:l){fin=fin&&std::isfinite(y);worst=std::max(worst,(double)std::abs(y));}} cpu=std::max(cpu,us/n/1333.3*100);}
 ck("random settings finite, peak <= 1",fin&&worst<=1,worst); ck("worst cpu %",cpu<85,cpu);
 // ブースト: 帯域ごとに持ち上がる量
 for(int b=0;b<3;++b){dsp::Biquad q; if(b==2)q.highShelf(48000,1800,18);else q.peak(48000,b?800:250,.6,18); double g[3]; const double f[]={250,800,5000}; for(int k=0;k<3;++k){q.reset();double m=0;for(int i=0;i<20000;++i){double y=q.process(std::sin(2*M_PI*f[k]*i/48000));if(i>10000)m=std::max(m,std::abs(y));}g[k]=20*std::log10(m);} printf("  band %d: 250Hz %+.1f  800Hz %+.1f  5kHz %+.1f dB\n",b,g[0],g[1],g[2]);}
 return bad; }
