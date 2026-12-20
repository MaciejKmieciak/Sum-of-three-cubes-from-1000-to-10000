// Booker and Sutherland, section 2.1, finite Euler product for priority only.
// No primality or density approximation enters the search.
#include <algorithm>
#include <vector>
#include <cstdint>
#include <cmath>
#include <cstdio>
#include <cstdlib>
using namespace std;
using U=uint64_t;
U power(U a,unsigned e,unsigned p){
 U r=1;
 while(e){if(e&1)r=r*a%p;a=a*a%p;e>>=1;}
 return r;
}
double factor(int k,int p,int ap){
 if(p==3){
  int cnt=0;
  for(int x=0;x<9;x++)for(int y=0;y<9;y++)for(int z=0;z<9;z++)
    if((x%3||y%3||z%3)&&(x*x*x+y*y*y+z*z*z-k)%27==0)++cnt;
  return cnt/27.0+(k%27==0?factor(k/27,3,0):0.);
 }
 double q=p;
 if(k%p==0){
   // Nonzero mod-p triples lift nonsingularly. A common p contributes
   // the full local density for k/p^3 when p^3 divides k.
   double v=1+((q-1)*ap-1)/(q*q);
   if(p<=21 && k%(p*p*p)==0)v+=factor(k/(p*p*p),p,ap);
   return v;
 }
 if(p%3!=1)return 1;
 int c=power(k,(p-1)/3,p)==1?2:-1;
 return 1+3*c/q-ap/(q*q);
}
int main(int argc,char**argv){
 if(argc!=2)return 2;
 int lim=atoi(argv[1]);if(lim<10000||lim>50000000)return 2;
 vector<bool> prime(lim+1,true);
 for(int i=2;i*i<=lim;i++)if(prime[i])for(int j=i*i;j<=lim;j+=i)prime[j]=false;
 vector<int16_t> aa(lim+1);
 for(int b=1;27*b*b<=4*lim;b++)
   for(int a=1;a*a+27*b*b<=4*lim;a++){
     int m=a*a+27*b*b;if(m%4==0)aa[m/4]=(a%3==1?a:-a);
   }
 vector<int> ps;
 for(int p=2;p<=lim;p++)if(prime[p]&&(p<=10000||p%3==1)){
    if(p%3==1&&!aa[p])return 3;
    ps.push_back(p);
 }
 const double inf=tgamma(1./3)*tgamma(1./3)/(9*tgamma(2./3));
 int n;
 while(scanf("%d",&n)==1){
   if(n<1||n>10000)return 4;
   long double v=inf,half=inf;
   for(int p:ps){
     v*=factor(n,p,aa[p]);
     if(p<=lim/2)half=v;
   }
   printf("%d %.15Lg %.15Lg\n",n,v,half);
 }
}
