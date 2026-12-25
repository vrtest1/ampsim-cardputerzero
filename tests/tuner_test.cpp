#include "../src/Tuner.h"
#include <chrono>
#include <cstdio>
#include <random>
int main(){ Tuner t; std::mt19937 g(3); std::normal_distribution<double> nz(0,1); std::uniform_real_distribution<double> u(0,6.283); int bad=0,total=0; double worst=0; double us=0;
 const char* names[]={"B1","D2","Eb2","E2","A2","D3","G3","B3","E4","E5","E6"}; const double fs[]={61.735,73.416,77.782,82.407,110,146.832,195.998,246.942,329.628,659.255,1318.51};
 for(int fi=0;fi<11;++fi){ double w=0; int miss=0,n=0;
  for(double cents:{-45.,-10.,0.,3.,30.}) for(double amp:{0.3,0.003}) for(int shape=0;shape<3;++shape) for(int rep=0;rep<4;++rep){
   double f=fs[fi]*std::pow(2,cents/1200),B=rep%2?0:4e-5; std::vector<float> x(Tuner::N); double ph[12]; for(auto&p:ph)p=u(g);
   for(int i=0;i<Tuner::N;++i){ double s=0,q=i/48000.0; for(int h=1;h<=12;++h){ double fh=f*h*std::sqrt((1+B*h*h)/(1+B)); if(fh>20000)break; double a=shape==0?1.0/h:shape==1?(h==1?0.25:1.0/h):std::abs(std::sin(h*0.9))/h; s+=a*std::sin(6.283185307*fh*q+ph[h-1])*std::exp(-q*(1+0.4*h)); }
     x[i]=(float)(amp*s+2e-5*nz(g)+3e-5*std::sin(6.283185307*50*q)); }
   auto a=std::chrono::steady_clock::now(); double r=t.detect(x.data()); us+=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-a).count();
   ++n; if(r<=0){++miss;continue;} double e=1200*std::log2(r/f); if(std::abs(e)>20)++miss; else w=std::max(w,std::abs(e)); }
  printf("%-4s %7.1fHz  miss %d/%d  worst %.2f cent\n",names[fi],fs[fi],miss,n,w); bad+=miss; total+=n; worst=std::max(worst,w); }
 std::vector<float> x(Tuner::N); int fp=0; for(int k=0;k<200;++k){ for(auto&v:x)v=(float)(2e-5*nz(g)); if(t.detect(x.data())>0)++fp; } int fp2=0; for(int k=0;k<200;++k){ for(auto&v:x)v=(float)(0.05*nz(g)); if(t.detect(x.data())>0)++fp2; }
 printf("miss %d/%d worst %.2f  false: hiss %d/200 noise %d/200  %.0fus each\n",bad,total,worst,fp,fp2,us/total); return 0; }
