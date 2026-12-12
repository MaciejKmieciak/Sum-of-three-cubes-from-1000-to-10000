// Native largest-prime-factor engine. GNU/Clang C++17, exact bounded arithmetic.
// Python retains scheduling, checkpointing, final verification, reciprocity
// and arbitrary-precision fallback. Native arithmetic is bounded explicitly.
// At |z| <= 1e12, 4*|n-z^3| < 4.1e36 < 2^127; d <= 1e12.
// Prime powers used by root lifting are also <= 1e12.
// Root products and CRT intermediates fit unsigned 128 bits. The reconstructed
// components fit signed 64 bits, and the square-root approximation is corrected
// by exact integer comparisons before accepting a candidate.
// Only exact modular necessary conditions are used for pruning.
#include <algorithm>
#include <array>
#include <cstdint>
#include <cmath>
#include <vector>
#include <map>
#include <list>
#include <unordered_map>
#include <stdexcept>
using U=uint64_t; using I=int64_t; using W=__int128_t; using UW=__uint128_t;
using Roots=std::vector<U>;
constexpr U D_LIMIT=1000000000000ULL, Z_LIMIT=1000000000000ULL,
            N_LIMIT=1000000000000ULL, L=3ULL*64*63*65*11*17*19*23*31;
constexpr U COFACTOR=100000, ROOT_CACHE_LIMIT=100000;
static_assert(COFACTOR*COFACTOR <= D_LIMIT, "cofactor bound");
static_assert(L <= UINT64_MAX/100000, "dense Horner products fit uint64_t");
static U mod(W x,U q){ W r=x%q; return U(r<0?r+q:r); }
static U mul(U a,U b,U q){return q<=UINT32_MAX ? a*b%q : U(UW(a)*b%q);}
// Binary modular exponentiation with a 64-bit fast path for small moduli.
static U power(U a,U e,U q){ U r=1%q; while(e){if(e&1)r=mul(r,a,q);e>>=1;if(e)a=mul(a,a,q);}return r; }
static U inv(U a,U q){W x=0,y=1;U b=q;while(a){U t=b/a,c=b%a;b=a;a=c;W z=x-W(t)*y;x=y;y=z;}if(b!=1)throw std::runtime_error("inverse");return mod(x,q);}
static W cube(I x){return W(x)*x*x;}
// Unit roots: inverse exponent, 3-adic lifting, or the 3-primary subgroup.
static Roots unit(U a,U p,U q){
 if(p%3==2){U phi=q-q/p; return {power(a,(phi%3==1?2*phi+1:phi+1)/3,q)};}
 if(p==3){if(q==3)return {a%3};if(a%9!=1&&a%9!=8)return {};U r=a%3,m=9;while(m<q){r+=mod((W(a)-cube(r))/m,3)*(m/3);m*=3;}return {r,r+q/3,r+2*(q/3)};}
 U a0=a%p;if(power(a0,(p-1)/3,p)!=1)return {};
 U t=p-1,o=1;while(t%3==0){t/=3;o*=3;}
 U nr=2;while(power(nr,(p-1)/3,p)==1)++nr;
 U g=power(nr,t,p),omega=power(g,o/3,p),u=t>1?inv(3,t):0,r=power(a0,u,p);
 if(o>3){U b=power(a0,mod(1-W(3)*u,p-1),p),log=0,place=3;
  while(place<o&&b!=1){U dv=power(b,o/(3*place),p),digit=dv==1?0:dv==omega?1:2;if(digit){U off=digit*place;log+=off;b=mul(b,power(g,o-off,p),p);}place*=3;}
  r=mul(r,power(g,log/3,p),p);}
 Roots out{r,mul(r,omega,p),mul(r,mul(omega,omega,p),p)};
 if(q!=p)for(auto &v:out){U inverse=inv(mod(3*W(v)*v,p),p),m=p;while(m<q){U digit=mul(mod((W(a)-cube(v))/m,p),inverse,p);v+=digit*m;m*=p;}}
 std::sort(out.begin(),out.end());return out;
}
// Singular roots: valuation decomposition or all multiples of p^ceil(e/3).
static Roots roots_raw(U a,U p,U q){
 if(a%p)return unit(a,p,q);if(q==p)return {0};
 if(!a){U step=1;W v=1;while(v<q){v*=W(p)*p*p;step*=p;}Roots r;for(U i=0;i<q;i+=step)r.push_back(i);return r;}
 U valuation=0,reduced=q,scale=1;while(a%p==0){a/=p;reduced/=p;++valuation;}if(valuation%3)return {};for(U i=0;i<valuation/3;++i)scale*=p;
 Roots local=unit(a,p,reduced),r;for(U j=0;j<scale*scale;++j)for(U x:local)r.push_back(scale*(x+j*reduced));return r;
}
static Roots roots_for(U n,U p,U q){Roots r=roots_raw(n%q,p,q);if(p==3)r.erase(std::remove_if(r.begin(),r.end(),[&](U x){return mod(cube(x),3*q)!=n%(3*q);}),r.end());return r;}
static Roots combine(U m,const Roots&r,U q,const Roots&t){if(m==1)return t;U v=inv(m%q,q);Roots out;out.reserve(r.size()*t.size());for(U a:r)for(U b:t)out.push_back(a+m*mul(mod(W(b)-a,q),v,q));return out;}
struct Row{U m,largest;Roots roots;};
struct Table{U n,limit;std::vector<Row> rows;};
static std::list<Table> tables; // process-local LRU, same memory bound as V5
static std::vector<U> small;
static U small_limit=0;
// Exact floor square root: floating point is only a starting approximation.
static U isqrt(U x){U t=U(std::sqrt((long double)x));while(UW(t)*t>x)--t;while(UW(t+1)*(t+1)<=x)++t;return t;}
// All non-largest prime factors of d <= hi are <= floor(sqrt(hi)).
// Keep the full cofactor table domain available even for small hi. Grow
// geometrically and retain the sieve per process; never truncate on a smaller job.
static void init_primes(U hi){
 U need=std::max(COFACTOR,isqrt(hi));if(need<=small_limit)return;
 U bound=std::max(COFACTOR,small_limit),maximum=isqrt(D_LIMIT);
 while(bound<need)bound=std::min(maximum,bound*2);
 std::vector<bool> sieve(bound+1,true);sieve[0]=sieve[1]=false;
 for(U p=2;p<=bound/p;++p)if(sieve[p])for(U k=p*p;k<=bound;k+=p)sieve[k]=false;
 std::vector<U> primes;for(U p=2;p<=bound;++p)if(sieve[p])primes.push_back(p);
 small.swap(primes);small_limit=bound;
}
// Shared, naturally aligned uint32_t in multiprocessing shared memory.
// GCC/Clang lock-free atomics operate on the shared mapping across processes.
static_assert(__atomic_always_lock_free(sizeof(uint32_t), nullptr), "32-bit atomics must be lock-free");
static bool stopped(const uint32_t* flag){return flag && __atomic_load_n(flag,__ATOMIC_ACQUIRE)!=0;}
extern "C" int cubes_stop_get(const uint32_t* flag){return stopped(flag);}
extern "C" void cubes_stop_set(uint32_t* flag){__atomic_store_n(flag,1U,__ATOMIC_RELEASE);}
struct Cancelled{};
using Callback=int(*)(U,U,const U*,U); // reason: 0 exact Python fallback; 3 enumeration
struct Engine{
 U n,lo,hi,zmin,zmax,mask;I cr;const uint8_t* three;Callback cb; I* answer;const uint32_t* stop=nullptr;U visited=0,positions=0,ticks=0;
 bool cancelled() const {return stopped(stop);}
 std::unordered_map<U,Roots> cache; bool enumerate_only=false;
 bool allowed(U d){return (mask>>(d%27))&1;}
 Roots roots(U p,U q){if(q>ROOT_CACHE_LIMIT)return roots_for(n,p,q);auto it=cache.find(q);if(it!=cache.end())return it->second;auto r=roots_for(n,p,q);cache.emplace(q,r);return r;}
 // Recursion uses strictly descending prime factors: no duplicated modulus.
 template<class F> int products(U limit,size_t idx,U m,const Roots&r,U largest,F& f){if((++ticks&4095)==0&&cancelled())throw Cancelled{};int rc=f(m,r,largest);if(rc)return rc;U maxp=limit/m;idx=std::min(idx,size_t(std::upper_bound(small.begin(),small.end(),maxp)-small.begin()));while(idx){U p=small[--idx];for(U q=p;q<=maxp;){Roots t=roots(p,q);if(t.empty())break;Roots rr=combine(m,r,q,t);rc=products(limit,idx,m*q,rr,largest==1?p:largest,f);if(rc)return rc;if(q>maxp/p)break;q*=p;}}return 0;}
 const std::vector<Row>& table(U limit){for(auto it=tables.begin();it!=tables.end();++it)if(it->n==n&&it->limit==limit){tables.splice(tables.begin(),tables,it);return tables.front().rows;}Table t{n,limit,{}};auto collect=[&](U m,const Roots&r,U p){t.rows.push_back({m,p,r});return 0;};products(limit,std::upper_bound(small.begin(),small.end(),limit)-small.begin(),1,Roots{0},1,collect);std::sort(t.rows.begin(),t.rows.end(),[](auto&a,auto&b){return a.m<b.m;});tables.push_front(std::move(t));if(tables.size()>32)tables.pop_back();return tables.front().rows;}
 static bool qr(U q,U p){static const auto masks=[](){std::array<U,66> a{};for(U m:{64,9,5,7,11,13,17,19,23,31})for(U x=0;x<m;++x)a[m]|=U(1)<<(x*x%m);return a;}();return (masks[p]>>(q%p))&1;}
 bool exact(U d,I z){
  W A=W(n)-cube(z),aabs=A<0?-A:A,V=4*(aabs/d)-W(d)*d;
  if(A&&aabs%d==0&&V>=0&&V%3==0){UW Q=V/3;U t=U(std::sqrt((long double)Q));while(UW(t)*t>Q)--t;while(UW(t+1)*(t+1)<=Q)++t;if(UW(t)*t==Q&&t%2==d%2){I s=A>0?I(d):-I(d);answer[0]=(s+I(t))/2;answer[1]=(s-I(t))/2;answer[2]=z;return true;}}return false;
 }
 static bool passes(U v,U d){if(v%3)return false;U q=v/3;return q%4==d%2&&qr(q,64)&&qr(q,9)&&qr(q,5)&&qr(q,7)&&qr(q,11)&&qr(q,13)&&qr(q,17)&&qr(q,19)&&qr(q,23)&&qr(q,31);}
 // Restrict the quotient polynomial modulo coprime factors. The wheel
 // lifts only allowed residue classes; a full residue check follows.
 int dense_batch(U d,I z0,U stride,I sign,U count){
  U c0=mod(4*sign*((W(n)-cube(z0))/d)-W(d)*d,L),c1=mod(-12*W(sign)*z0*z0*stride,L),c2=mod(-12*W(sign)*z0*d*stride*stride,L),c3=mod(-4*W(sign)*d*d*stride*stride*stride,L);
  U step=d*stride;positions+=count;
  if(count<2048){U v=c0,f=(c1+c2+c3)%L,g=(2*c2+6*c3)%L,h=6*c3%L;for(U k=0;k<count;++k){if(passes(v,d)&&exact(d,z0+I(k*step)))return 1;v+=f;if(v>=L)v-=L;f+=g;if(f>=L)f-=L;g+=h;if(g>=L)g-=L;}return 0;}
  constexpr U mods[]={64,27,5,7,11,13,17,19,23,31};constexpr U inverses[]={43,0,2,5,4,9,6,13,8,21};
  U allowed[10]={},sizes[10]={};bool usedmod[10]={};
  for(int i=0;i<10;++i){U m=mods[i],a=c0%m,b=c1%m,c=c2%m,e=c3%m;for(U k=0;k<m;++k){U v=(((e*k+c)*k+b)*k+a)%m,q=i==1?v/3:v*inverses[i]%m;if((i!=1||v%3==0)&&qr(q,i==1?9:m)&&(i!=0||q%4==d%2)){allowed[i]|=U(1)<<k;++sizes[i];}}if(!sizes[i])return 0;}
  std::array<U,8192> a,b;U* offsets=a.data(),*scratch=b.data();offsets[0]=0;U used=1,period=1;
  for(int t=0;t<10;++t){int best=-1;double score=0;for(int i=0;i<10;++i){U m=mods[i];if(usedmod[i]||sizes[i]==m||period*m>2000000||used*sizes[i]>8192)continue;double s=(double(count)/period)*(1-double(sizes[i])/m)/m;if(s>score&&s>=1){best=i;score=s;}}if(best<0)break;U m=mods[best],nu=0;for(U j=0;j<m;++j)for(U i=0;i<used;++i){U k=offsets[i]+j*period;if((allowed[best]>>(k%m))&1)scratch[nu++]=k;}std::swap(offsets,scratch);used=nu;period*=m;usedmod[best]=true;}
  for(U i=0;i<used;++i)for(U k=offsets[i];k<count;k+=period){U v=((((c3*k+c2)%L*k+c1)%L*k+c0)%L);if(passes(v,d)&&exact(d,z0+I(k*step)))return 1;}
  return 0;
 }
 // Split by sign of n-z^3, and when necessary by the 81-adic mask.
 int dense(U d,const Roots&r){
  const uint8_t* row=three+(d%81)*81;bool restricted=std::find(row,row+81,0)!=row+81;
  if(restricted&&d%3==0)return cb(d,r.size(),r.data(),0);
  for(U root:r)for(int j=0;j<(zmin?2:1);++j){I a=j?I(zmin):-I(zmax),b=j?I(zmax):zmin?-I(zmin):I(zmax);
   for(I sign:{I(1),I(-1)}){I lo=sign==1?a:std::max(a,cr+1),hi2=sign==1?std::min(b,cr):b;if(lo>hi2)continue;I first=lo+I(mod(W(root)-lo,d));if(first>hi2)continue;
    U stride=restricted&&d%3?81:1;
    for(U k=0;k<stride;++k){I z=first+I(k*d);if(z>hi2)break;if(stride==81&&!row[mod(z,81)])continue;
     U step=d*stride;for(;z<=hi2;){if(cancelled())return 2;U count=std::min(U(100000),U(hi2-z)/step+1);int rc=dense_batch(d,z,stride,sign,count);if(rc)return rc;z+=I(step*count);}
    }
   }
  }return 0;
 }
 // Short progressions use finite differences of the exact quotient.
 int screen(U d,const Roots&r){
  ++visited;if(enumerate_only)return cb(d,r.size(),r.data(),3);if(cancelled())return 2;
  U cap=2*((zmax-zmin)/d+1)+2;if(cap>2048||r.size()>100000/cap)return dense(d,r);
  U d2=mod(W(d)*d,L),delta3=mod(-6*W(d)*d,L); W exactd2=W(d)*d;
  for(U root:r)for(int j=0;j<(zmin?2:1);++j){I a=j?I(zmin):-I(zmax),b=j?I(zmax):zmin?-I(zmin):I(zmax);I z=a+I(mod(W(root)-a,d));if(z>b)continue;
   U w=mod((W(n)-cube(z))/d,L),f=mod(-3*W(z)*z-3*W(z)*d-exactd2,L),g=mod(-6*W(z)*d-6*exactd2,L);
   for(;z<=b;z+=I(d)){
    ++positions;
    if(three[(d%81)*81+mod(z,81)]){I v=I(4*w)-I(d2);if(z>cr)v=-I(4*w)-I(d2);v%=I(L);if(v<0)v+=L;if(passes(v,d)&&exact(d,z))return 1;}
    w+=f;if(w>=L)w-=L;f+=g;if(f>=L)f-=L;g+=delta3;if(g>=L)g-=L;
   }
  }return 0;
 }
 int prime(U p){if(p==1)return lo<=1&&allowed(1)?screen(1,Roots{0}):0;if(p>hi||(lo+p-1)/p>hi/p)return 0;
  if(hi/p<=COFACTOR&&(p>hi/p||p>=64)){
   for(U q=p;q<=hi;){Roots t=roots(p,q);if(t.empty())break;U cap=hi/q,lim=1;while(lim<cap)lim*=2;lim=std::min(lim,COFACTOR);const auto& rows=table(lim);auto it=std::lower_bound(rows.begin(),rows.end(),(lo+q-1)/q,[](auto&a,U m){return a.m<m;});for(;it!=rows.end()&&it->m<=cap;++it){U d=it->m*q;if(it->largest<p&&allowed(d)){int rc=screen(d,combine(it->m,it->roots,q,t));if(rc)return rc;}}if(q>hi/p)break;q*=p;}return 0;
  }
  size_t idx=std::upper_bound(small.begin(),small.end(),std::min(p-1,hi/p))-small.begin();
  // init_primes(hi) guarantees min(p-1,hi/p) is within the prime table.
  for(U q=p;q<=hi;){Roots t=roots(p,q);if(t.empty())break;auto test=[&](U d,const Roots&r,U){return d>=lo&&allowed(d)?screen(d,r):0;};int rc=products(hi,idx,q,t,p,test);if(rc)return rc;if(q>hi/p)break;q*=p;}return 0;
 }
};
extern "C" int cubes_native_abi(){return 3;}
extern "C" int cubes_native(U n,U lo,U hi,U zmin,U zmax,I cr,U mask,const uint8_t* three,const U* primes,U count,Callback cb,I* answer,U* stats,const uint32_t* stop){
 if(!n||n>N_LIMIT||!lo||lo>hi||hi>D_LIMIT||zmin>zmax||zmax>Z_LIMIT)return -1;
 try{if(stopped(stop))return 2;init_primes(hi);Engine e{n,lo,hi,zmin,zmax,mask,cr,three,cb,answer,stop};int rc=0;
  try{for(U i=0;i<count;++i){if(e.cancelled()){rc=2;break;}rc=e.prime(primes[i]);if(rc)break;}}catch(const Cancelled&){rc=2;}
  stats[0]=e.visited;stats[1]=e.positions;return rc;}catch(...){return -2;}
}
extern "C" int cubes_roots(U n,U p,U q,U* out,U cap){try{auto r=roots_for(n,p,q);if(r.size()>cap)return -1;std::copy(r.begin(),r.end(),out);return int(r.size());}catch(...){return -2;}}

extern "C" int cubes_enumerate(U n,U lo,U hi,U mask,const U* primes,U count,Callback cb){
 if(!n||n>N_LIMIT||!lo||lo>hi||hi>D_LIMIT)return -1;
 try{init_primes(hi);Engine e{n,lo,hi,0,0,mask,0,nullptr,cb,nullptr};e.enumerate_only=true;for(U i=0;i<count;++i){int rc=e.prime(primes[i]);if(rc)return rc;}return 0;}catch(...){return -2;}
}
