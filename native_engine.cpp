// V13: canonical Booker–Sutherland CRT search; V8 arithmetic retained.
// signed-64-bit search coordinates, exact adaptive-width intermediates.
// The fast path retains 128-bit reconstruction; large candidates use 256 bits.
// All progression residues are exact, including when a full cube overflows 128 bits.
#include <algorithm>
#include <numeric>
#include <array>
#include <cstdint>
#include <cmath>
#include <vector>
#include <map>
#include <list>
#include <unordered_map>
#include <stdexcept>
#include <limits>
#include <cstdlib>
#include <fstream>
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#ifdef GMP_WIDE
#include <gmpxx.h>
#else
#include <boost/multiprecision/cpp_int.hpp>
#endif
static uint64_t wide_calls=0;
extern "C" uint64_t wide_count(){return wide_calls;}
#ifdef CUBES_PRIMESIEVE
#include <primesieve.hpp>
#endif
using U=uint64_t; using I=int64_t; using W=__int128_t; using UW=__uint128_t;
using Roots=std::vector<U>;
static thread_local std::vector<std::array<W,3>> found;
extern "C" void clear_hits(){found.clear();}
extern "C" U hit_count(){return found.size();}
extern "C" void get_hit(U i,U* dst){for(int j=0;j<3;j++){UW v=UW(found.at(i)[j]);dst[2*j]=U(v);dst[2*j+1]=U(v>>64);}}
constexpr U D_LIMIT=INT64_MAX, Z_LIMIT=INT64_MAX, FAST_Z=3000000000000ULL, UCUBE_Z=6900000000000ULL,
            N_LIMIT=1000000000000ULL, L=3ULL*64*63*65*11*17*19*23*31;
constexpr U COFACTOR=100000, ROOT_CACHE_LIMIT=100000;
static_assert(COFACTOR*COFACTOR <= D_LIMIT, "cofactor bound");
static_assert(L <= UINT64_MAX/100000, "dense Horner products fit uint64_t");
static U mod(W x,U q){ W r=x%q; return U(r<0?r+q:r); }
static U mul(U a,U b,U q){return q<=UINT32_MAX ? a*b%q : U(UW(a)*b%q);}
// For q <= 2^63-1, t < q^2 and the correction < 2^64*q: their sum fits 128 bits.
struct Montgomery {
 U q, neg_inv, one;
 explicit Montgomery(U m):q(m){U v=1;for(int i=0;i<6;++i)v*=2-q*v;neg_inv=0-v;one=U((UW(1)<<64)%q);}
 U reduce(UW t) const {U r=U((t+UW(U(t)*neg_inv)*q)>>64);return r>=q?r-q:r;}
 U encode(U a) const {return U(UW(a)*one%q);}
 U product(U a,U b) const {return reduce(UW(a)*b);}
};
static U power(U a,U e,U q){
 if(q>=64 && (q&1)){Montgomery m(q);U r=m.one;a=m.encode(a);while(e){if(e&1)r=m.product(r,a);e>>=1;if(e)a=m.product(a,a);}return m.reduce(r);}
 U r=1%q;while(e){if(e&1)r=mul(r,a,q);e>>=1;if(e)a=mul(a,a,q);}return r;
}
// Alternating Euclid coefficients and each update have magnitude <= q <= INT64_MAX.
static U inv(U a,U q){I x=0,y=1;U b=q;while(a){U t=b/a,c=b%a;b=a;a=c;I z=x-I(t)*y;x=y;y=z;}if(b!=1)throw std::runtime_error("inverse");return U(x<0?x+I(q):x);}
static U difference(U a,U b,U q){a%=q;b%=q;return a>=b?a-b:a+q-b;}
static W cube(I x){return W(x)*x*x;} // only called with |x| <= FAST_Z
static U cube_mod(U a,U q){a%=q;return mul(mul(a,a,q),a,q);}
// Exact quotient residue. For u=|z|, write u^2=A*d+B and B*u=C*d+E.
// floor(u^3/d)=A*u+C; all products before reduction fit unsigned 128 bits.
static U quotient_mod(U n,I z,U d,U m){
 if(z>=-I(FAST_Z)&&z<=I(FAST_Z))return mod((W(n)-cube(z))/d,m);
 U u=z<0?U(-W(z)):U(z); UW sq=UW(u)*u;
 if(u<=UCUBE_Z){UW c=sq*u;U q=U((z<0?c+n:c-n)/d%m);return z<0||!q?q:m-q;}
 UW a=sq/d, bu=(sq%d)*u;
 U q=(U(a%m)*(UW(u%m)) + (bu/d)%m)%m;
 if(z>=0)return mod(W(n/d)-q,m);
 return U((UW(n/d)%m+q+(UW(n%d)+bu%d)/d)%m);
}
static U lift_digit(U a,U r,U m,U p){U next=m*p;return difference(a,cube_mod(r,next),next)/m;}

// Unit roots: inverse exponent, 3-adic lifting, or the 3-primary subgroup.
static Roots unit(U a,U p,U q){
 if(p%3==2){U phi=q-q/p; return {power(a,(phi%3==1?2*phi+1:phi+1)/3,q)};}
 if(p==3){if(q==3)return {a%3};if(a%9!=1&&a%9!=8)return {};U r=a%3,m=9;while(m<q){r+=lift_digit(a,r,m,3)*(m/3);m*=3;}return {r,r+q/3,r+2*(q/3)};}
 U a0=a%p;if(power(a0,(p-1)/3,p)!=1)return {};
 U t=p-1,o=1;while(t%3==0){t/=3;o*=3;}
 U nr=2;while(power(nr,(p-1)/3,p)==1)++nr;
 U g=power(nr,t,p),omega=power(g,o/3,p),u=t>1?inv(3,t):0,r=power(a0,u,p);
 if(o>3){U b=power(a0,mod(1-W(3)*u,p-1),p),log=0,place=3;
  while(place<o&&b!=1){U dv=power(b,o/(3*place),p),digit=dv==1?0:dv==omega?1:2;if(digit){U off=digit*place;log+=off;b=mul(b,power(g,o-off,p),p);}place*=3;}
  r=mul(r,power(g,log/3,p),p);}
 Roots out{r,mul(r,omega,p),mul(r,mul(omega,omega,p),p)};
 if(q!=p)for(auto &v:out){U inverse=inv(mod(3*W(v)*v,p),p),m=p;while(m<q){U digit=mul(lift_digit(a,v,m,p),inverse,p);v+=digit*m;m*=p;}}
 std::sort(out.begin(),out.end());return out;
}
// Singular roots: valuation decomposition or all multiples of p^ceil(e/3).
static Roots roots_raw(U a,U p,U q){
 if(a%p)return unit(a,p,q);if(q==p)return {0};
 if(!a){U step=1;W v=1;while(v<q){v*=W(p)*p*p;step*=p;}Roots r;for(U i=0;i<q;i+=step)r.push_back(i);return r;}
 U valuation=0,reduced=q,scale=1;while(a%p==0){a/=p;reduced/=p;++valuation;}if(valuation%3)return {};for(U i=0;i<valuation/3;++i)scale*=p;
 Roots local=unit(a,p,reduced),r;for(U j=0;j<scale*scale;++j)for(U x:local)r.push_back(scale*(x+j*reduced));return r;
}
static Roots roots_for(U n,U p,U q){Roots r=roots_raw(n%q,p,q);if(p==3)r.erase(std::remove_if(r.begin(),r.end(),[&](U x){return cube_mod(x,3*q)!=n%(3*q);}),r.end());return r;}
// Compose modulo the smaller factor, reducing the cost of the inverse and
// all modular products. Preserve the original root traversal order.
static Roots combine(U m,const Roots&r,U q,const Roots&t){
 if(m==1)return t;Roots out;out.reserve(r.size()*t.size());
 if(m<q){U v=inv(q%m,m);for(U a:r)for(U b:t)out.push_back(b+q*mul(difference(a,b,m),v,m));}
 else {U v=inv(m%q,q);for(U a:r)for(U b:t)out.push_back(a+m*mul(difference(b,a,q),v,q));}
 return out;
}
#include "admissibility.hpp"
struct Row{U m,largest;Roots roots;};
struct Table{U n,limit;std::vector<Row> rows;};
static std::list<Table> tables; // process-local LRU, same memory bound as V5
// A coordinator creates a private, immutable uint32 prime file per run.
// Spawned workers map the same pages read-only; a local table is used for direct API calls.
static std::vector<uint32_t> local_primes;
struct PrimeView {const uint32_t* data=nullptr;size_t count=0;
 const uint32_t* begin()const{return data;} const uint32_t* end()const{return data+count;}
 U operator[](size_t i)const{return data[i];}};
static PrimeView small; static U small_limit=0;
static void* mapped=nullptr;static size_t mapped_len=0;
static U isqrt(U x){U t=U(std::sqrt((long double)x));while(UW(t)*t>x)--t;while(UW(t+1)*(t+1)<=x)++t;return t;}
// Complete odd-only segmented sieve. Used when libprimesieve is unavailable.
static std::vector<uint32_t> generate_small(U bound){
#ifdef CUBES_PRIMESIEVE
 std::vector<uint32_t> out;primesieve::generate_primes(bound,&out);return out;
#else
 std::vector<uint32_t> out;if(bound<2)return out;out.push_back(2);
 U root=isqrt(bound);std::vector<bool> flags(root+1,true);std::vector<U> base;
 for(U p=3;p<=root;p+=2)if(flags[p]){base.push_back(p);if(p<=root/p)for(U k=p*p;k<=root;k+=2*p)flags[k]=false;}
 constexpr U WID=1<<20;
 for(U left=3;left<=bound;left+=2*WID){U right=std::min(bound,left+2*(WID-1));std::vector<uint8_t> good((right-left)/2+1,1);
 for(U p:base){if(p>right/p)break;U k=std::max(p*p,((left+p-1)/p)*p);if(!(k&1))k+=p;for(;k<=right;k+=2*p)good[(k-left)/2]=0;}
 for(U i=0;i<good.size();++i)if(good[i])out.push_back(uint32_t(left+2*i));}return out;
#endif
}
extern "C" int cubes_write_primes(const char* path,U bound){try{
 if(bound<COFACTOR||bound>isqrt(D_LIMIT))return -1;auto p=generate_small(bound);
 std::ofstream f(path,std::ios::binary|std::ios::trunc);U size=p.size();f.write((char*)&bound,8);f.write((char*)&size,8);f.write((char*)p.data(),size*4);f.close();return f?0:-2;
 }catch(...){return -2;}}
static void init_primes(U hi){
 U need=std::max(COFACTOR,isqrt(hi));if(need<=small_limit)return;
 if(const char* path=std::getenv("CUBES_INTERNAL_PRIME_TABLE");path&&access(path,F_OK)==0){
  int fd=open(path,O_RDONLY);if(fd<0)throw std::runtime_error("shared prime file open");struct stat st{};
  if(fstat(fd,&st)||st.st_size<16){close(fd);throw std::runtime_error("shared prime file stat");}
  size_t len=st.st_size;void* ptr=mmap(nullptr,len,PROT_READ,MAP_SHARED,fd,0);close(fd);if(ptr==MAP_FAILED)throw std::runtime_error("shared prime map");
  const U* header=(const U*)ptr;U bound=header[0],count=header[1];
  if(bound>isqrt(D_LIMIT)||count>(len-16)/4||16+4*count!=len||!count){munmap(ptr,len);throw std::runtime_error("shared prime file bounds");}
  if(bound>=need){if(mapped)munmap(mapped,mapped_len);mapped=ptr;mapped_len=len;small={(const uint32_t*)(header+2),size_t(count)};small_limit=bound;local_primes.clear();local_primes.shrink_to_fit();return;}
  munmap(ptr,len);
 }
 U bound=std::max(COFACTOR,small_limit),maximum=isqrt(D_LIMIT);while(bound<need)bound=std::min(maximum,bound*2);
 local_primes=generate_small(bound);small={local_primes.data(),local_primes.size()};small_limit=bound;
}
extern "C" int cubes_prime_backend(){
#ifdef CUBES_PRIMESIEVE
 return 1;
#else
 return 0;
#endif
}
extern "C" int cubes_primes(U lo,U hi,U* out,U cap){try{
 if(lo>hi||hi>D_LIMIT||hi-lo>1048575)return -1;if(hi<2)return 0;U n=0;
#ifdef CUBES_PRIMESIEVE
 std::vector<U> v;primesieve::generate_primes(std::max(U(2),lo),hi,&v);if(v.size()>cap)return -1;std::copy(v.begin(),v.end(),out);return int(v.size());
#else
 init_primes(hi);if(lo<=2&&hi>=2){if(n==cap)return -1;out[n++]=2;}
 U left=std::max(U(3),lo)|1;if(left>hi)return int(n);std::vector<uint8_t> flags((hi-left)/2+1,1);
 for(U p:small){if(p==2)continue;if(p>hi/p)break;U k=std::max(p*p,((left+p-1)/p)*p);if(!(k&1))k+=p;for(;k<=hi;k+=2*p)flags[(k-left)/2]=0;}
 for(U i=0;i<flags.size();++i)if(flags[i]){if(n==cap)return -1;out[n++]=left+2*i;}return int(n);
#endif
 }catch(...){return -2;}}
// Shared, naturally aligned uint32_t in multiprocessing shared memory.
// GCC/Clang lock-free atomics operate on the shared mapping across processes.
static_assert(__atomic_always_lock_free(sizeof(uint32_t), nullptr), "32-bit atomics must be lock-free");
static bool stopped(const uint32_t* flag){return flag && __atomic_load_n(flag,__ATOMIC_ACQUIRE)!=0;}
extern "C" int cubes_stop_get(const uint32_t* flag){return stopped(flag);}
extern "C" void cubes_stop_set(uint32_t* flag){__atomic_store_n(flag,1U,__ATOMIC_RELEASE);}
struct Cancelled{};
using Callback=int(*)(U,U,const U*,U); // reason: 0 exact Python fallback; 3 enumeration
#ifdef FAST9847
#include <memory>
#include "masks.hpp"
#include "pair.hpp"
#endif
// Exact small divisors for the hot CRT loop. floor(2^64/k) underestimates
// the quotient of a 64-bit x by at most one. k is in [2, COFACTOR].
static const auto reciprocals=[](){
 std::vector<U> v(COFACTOR+1);
 for(U k=2;k<=COFACTOR;++k)v[k]=U((UW(1)<<64)/k);
 return v;
}();
static inline U small_rem(U x,U k,U magic){
 U r=x-U((UW(x)*magic)>>64)*k;
 return r>=k?r-k:r;
}
static const auto inverses=[](){
 std::vector<uint16_t> tab(513*512/2);
 for(U k=2;k<=512;k++)for(U r=1;r<k;r++)
  if(std::gcd(r,k)==1)tab[k*(k-1)/2+r]=inv(r,k);
 return tab;
}();
// On old moduli intersect the segment with |z| > max(old_z, old_c*d).
// The new ceiling at each d is max(top, new_c*d). Columns are inclusive.
// A plain scan has split=0, both slopes zero, and top=clip_hi.
struct Region {
 U split=0,old_z=0,old_c=0,top=0,new_c=0,clip_lo=0,clip_hi=0;
};
struct Engine{
 U n,lo,hi,zmin,zmax,mask;I cr;const uint8_t* three;Callback cb; U* answer;const uint32_t* stop=nullptr;UW visited=0,positions=0;U ticks=0;
 Region region{};
 bool empty_column(U d) const {
  return region.old_c && d<=region.split && region.old_c>=region.new_c
      && region.old_c*d>=region.top;
 }
 bool cancelled() const {return stopped(stop);}
 std::unordered_map<U,Roots> cache; bool enumerate_only=false; bs9::Target* bs_target=nullptr;
 bool allowed(U d){if(!((mask>>(d%27))&1))return false;
  if(bs_target&&bs_target->specialized){for(auto& f:bs_target->factors)if(f.e==2&&d%f.p==0&&d%f.q!=0)return false;}
  return true;}
 // Called by the retained medium-density kernel. The generic V8 path pays
 // only this predictable branch; the specialized path performs full admissibility.
 bool dense_exact(U d,I z){if(bs_target&&bs_target->specialized&&!bs_target->admissible(bs_target->sum_sign(d)*I(d),z))return false;return exact(d,z);}
 Roots roots(U p,U q){if(q>ROOT_CACHE_LIMIT)return roots_for(n,p,q);auto it=cache.find(q);if(it!=cache.end())return it->second;auto r=roots_for(n,p,q);cache.emplace(q,r);return r;}
 // Recursion uses strictly descending prime factors: no duplicated modulus.
 template<class F> int products(U limit,size_t idx,U m,const Roots&r,U largest,F& f){if((++ticks&4095)==0&&cancelled())throw Cancelled{};int rc=f(m,r,largest);if(rc)return rc;U maxp=limit/m;idx=std::min(idx,size_t(std::upper_bound(small.begin(),small.end(),maxp)-small.begin()));while(idx){U p=small[--idx];for(U q=p;q<=maxp;){Roots t=roots(p,q);if(t.empty())break;Roots rr=combine(m,r,q,t);rc=products(limit,idx,m*q,rr,largest==1?p:largest,f);if(rc)return rc;if(q>maxp/p)break;q*=p;}}return 0;}
 const std::vector<Row>& table(U limit){for(auto it=tables.begin();it!=tables.end();++it)if(it->n==n&&it->limit>=limit){tables.splice(tables.begin(),tables,it);return tables.front().rows;}Table t{n,limit,{}};auto collect=[&](U m,const Roots&r,U p){t.rows.push_back({m,p,r});return 0;};products(limit,std::upper_bound(small.begin(),small.end(),limit)-small.begin(),1,Roots{0},1,collect);std::sort(t.rows.begin(),t.rows.end(),[](auto&a,auto&b){return a.m<b.m;});tables.push_front(std::move(t));if(tables.size()>32)tables.pop_back();return tables.front().rows;}
 static bool qr(U q,U p){static const auto masks=[](){std::array<U,66> a{};for(U m:{64,9,5,7,11,13,17,19,23,31})for(U x=0;x<m;++x)a[m]|=U(1)<<(x*x%m);return a;}();return (masks[p]>>(q%p))&1;}
 void put(int k,W v){UW u=UW(v);answer[2*k]=U(u);answer[2*k+1]=U(u>>64);}
 template<class Q> static bool square_filters(const Q& q){return qr(U(q%64),64)&&qr(U(q%9),9)&&qr(U(q%5),5)&&qr(U(q%7),7)&&qr(U(q%11),11)&&qr(U(q%13),13)&&qr(U(q%17),17)&&qr(U(q%19),19)&&qr(U(q%23),23)&&qr(U(q%31),31);}
 bool exact_fast(U d,I z){
   W A=W(n)-cube(z),aabs=A<0?-A:A,V=4*(aabs/d)-W(d)*d;
   if(A&&aabs%d==0&&V>=0&&V%3==0){UW Q=V/3;if(!square_filters(Q))return false;U t=U(std::sqrt((long double)Q));while(UW(t)*t>Q)--t;while(UW(t+1)*(t+1)<=Q)++t;if(UW(t)*t==Q&&t%2==d%2){W s=A>0?W(d):-W(d);return finish_solution(d,z,s,t);}}return false;
 }
 bool exact(U d,I z){
  if(z>=-I(FAST_Z)&&z<=I(FAST_Z))return exact_fast(d,z);
  U u=z<0?U(-W(z)):U(z);
  if(u<=UCUBE_Z){
   UW c=UW(u)*u*u,ab=z<0?c+n:c-n;if(ab%d)return false;UW q0=ab/d;
   if(q0<=(~UW(0))/4){UW four=4*q0,d2=UW(d)*d;if(four<d2)return false;UW v=four-d2;if(v%3)return false;UW q=v/3;
    if(!square_filters(q))return false;U t=U(std::sqrt((long double)q));while(UW(t)*t>q)--t;while(UW(t+1)*(t+1)<=q)++t;
    if(UW(t)*t!=q||t%2!=d%2)return false;W s=z<0?W(d):-W(d);return finish_solution(d,z,s,t);}
  }
  ++wide_calls;
#ifdef GMP_WIDE
  mpz_class A=mpz_class(n)-mpz_class(z)*z*z, ab=abs(A);
  if(!A || ab%d!=0)return false;
  mpz_class V=4*(ab/d)-mpz_class(d)*d;
  if(V<0||V%3!=0)return false;
  mpz_class Q=V/3;
  if(!mpz_perfect_square_p(Q.get_mpz_t()))return false;
  mpz_class t=sqrt(Q);
  if(t.get_ui()%2!=d%2)return false;
  mpz_class high=t>>64;
  W s=A>0?W(d):-W(d),tt=(W(high.get_ui())<<64)+t.get_ui();
  return finish_solution(d,z,s,tt);
#else
  using boost::multiprecision::int256_t;using boost::multiprecision::uint256_t;
  int256_t A=int256_t(n)-int256_t(z)*z*z,ab=A<0?-A:A,V=4*(ab/d)-int256_t(d)*d;
  if(!A||ab%d!=0||V<0||V%3!=0)return false;uint256_t q=uint256_t(V/3);if(!square_filters(q))return false;
  uint256_t t=sqrt(q);if(t*t!=q||U(t%2)!=d%2)return false;
  // |t| < 2^96 for signed-64 coordinates, hence reconstructed x,y fit signed 128.
  W s=A>0?W(d):-W(d),tt=W(t);return finish_solution(d,z,s,tt);
#endif
 }
 static bool passes(U v,U d){if(v%3)return false;U q=v/3;return q%4==d%2&&qr(q,64)&&qr(q,9)&&qr(q,5)&&qr(q,7)&&qr(q,11)&&qr(q,13)&&qr(q,17)&&qr(q,19)&&qr(q,23)&&qr(q,31);}
 // Restrict the quotient polynomial modulo coprime factors. The wheel
 // lifts only allowed residue classes; a full residue check follows.
 int dense_batch(U d,I z0,U stride,I sign,U count){
  U c0,c1,c2,c3;
  if(d<=1000000000000ULL && z0>=-I(FAST_Z)&&z0<=I(FAST_Z)){
   c0=mod(4*sign*((W(n)-cube(z0))/d)-W(d)*d,L);c1=mod(-12*W(sign)*z0*z0*stride,L);c2=mod(-12*W(sign)*z0*d*stride*stride,L);c3=mod(-4*W(sign)*d*d*stride*stride*stride,L);
  }else{
   U dm=d%L,zm=mod(z0,L),w=quotient_mod(n,z0,d,L),ds=mul(dm,stride,L);
   c0=mod(4*W(sign)*w-mul(dm,dm,L),L);c1=mod(-12*W(sign)*mul(mul(zm,zm,L),stride,L),L);c2=mod(-12*W(sign)*mul(mul(zm,ds,L),stride,L),L);c3=mod(-4*W(sign)*mul(mul(ds,ds,L),stride,L),L);
  }
  W step=W(d)*stride;positions+=count;
  if(count<2048){U v=c0%M,f=(c1+c2+c3)%M,g=(2*c2+6*c3)%M,h=6*c3%M;const auto& filter=short_filter()[d%2];for(U k=0;k<count;++k){if(filter[v]&&dense_exact(d,I(W(z0)+k*step)))return 1;v+=f;if(v>=M)v-=M;f+=g;if(f>=M)f-=M;g+=h;if(g>=M)g-=M;}return 0;}
  constexpr U mods[]={64,27,5,7,11,13,17,19,23,31};constexpr U inverses[]={43,0,2,5,4,9,6,13,8,21};
  U allowed[10]={},sizes[10]={};bool usedmod[10]={};
  for(int i=0;i<10;++i){U m=mods[i],a=c0%m,b=c1%m,c=c2%m,e=c3%m;for(U k=0;k<m;++k){U v=(((e*k+c)*k+b)*k+a)%m,q=i==1?v/3:v*inverses[i]%m;if((i!=1||v%3==0)&&qr(q,i==1?9:m)&&(i!=0||q%4==d%2)){allowed[i]|=U(1)<<k;++sizes[i];}}if(!sizes[i])return 0;}
  std::array<U,8192> a,b;U* offsets=a.data(),*scratch=b.data();offsets[0]=0;U used=1,period=1;
  for(int t=0;t<10;++t){int best=-1;double score=0;for(int i=0;i<10;++i){U m=mods[i];if(usedmod[i]||sizes[i]==m||period*m>2000000||used*sizes[i]>8192)continue;double s=(double(count)/period)*(1-double(sizes[i])/m)/m;if(s>score&&s>=1){best=i;score=s;}}if(best<0)break;U m=mods[best],nu=0;for(U j=0;j<m;++j)for(U i=0;i<used;++i){U k=offsets[i]+j*period;if((allowed[best]>>(k%m))&1)scratch[nu++]=k;}std::swap(offsets,scratch);used=nu;period*=m;usedmod[best]=true;}
  for(U i=0;i<used;++i)for(U k=offsets[i];k<count;k+=period){bool ok=true;for(int j=0;j<10;++j)if(!usedmod[j]&&sizes[j]!=mods[j]&&!(allowed[j]>>(k%mods[j])&1)){ok=false;break;}if(ok&&dense_exact(d,I(W(z0)+k*step)))return 1;}
  return 0;
 }
 // Split by sign of n-z^3, and when necessary by the 81-adic mask.
 int dense(U d,const Roots&r){
  const uint8_t* row=three+(d%81)*81;bool restricted=std::find(row,row+81,0)!=row+81;
  if(restricted&&std::none_of(row,row+81,[](uint8_t v){return v!=0;}))return 0;
  for(U root:r)for(int j=0;j<(zmin?2:1);++j){I a=j?I(zmin):-I(zmax),b=j?I(zmax):zmin?-I(zmin):I(zmax);
   for(I sign:{I(1),I(-1)}){I lo=sign==1?a:std::max(a,cr+1),hi2=sign==1?std::min(b,cr):b;if(lo>hi2)continue;W first=W(lo)+mod(W(root)-lo,d);if(first>hi2)continue;
    U stride=1;if(restricted){stride=81;U v=d;while(stride>1&&v%3==0){stride/=3;v/=3;}}
    for(U k=0;k<stride;++k){W z=first+W(k)*d;if(z>hi2)break;if(restricted&&!row[mod(z,81)])continue;
     W step=W(d)*stride;for(;z<=hi2;){if(cancelled())return 2;U count=U(std::min(W(100000),(W(hi2)-z)/step+1));int rc=dense_batch(d,I(z),stride,sign,count);if(rc)return rc;z+=step*count;}
    }
   }
  }return 0;
 }
 // The first tier uses 3*64*9*5*7, rather than the full wheel modulus.
 // Reduce d and z before calculating finite differences: all products fit U.
 // Survivors undergo the remaining exact quadratic-residue tests in exact().
 static constexpr U M=3*64*9*5*7;
 static const std::array<std::array<uint8_t,M>,2>& short_filter(){
  static const auto filters=[](){std::array<std::array<uint8_t,M>,2> f{};
   for(U v=0;v<M;v+=3){U q=v/3; if(qr(q,64)&&qr(q,9)&&qr(q,5)&&qr(q,7))f[q%4][v]=1;}
   return f;}();return filters;
 }
#include "canonical_search.hpp"
#ifdef FAST9847
#include "search9847.hpp"
 PairTarget* pair=nullptr;
#include "pair_search.hpp"
#endif
 int screen(U d,const Roots&r){
  if(enumerate_only)return cb(d,r.size(),r.data(),3);
  if(cancelled())return 2;
  zmin=region.clip_lo;
  if(d<=region.split)zmin=std::max(zmin,1+std::max(region.old_z,region.old_c*d));
  zmax=std::min(region.clip_hi,std::max(region.top,region.new_c*d));
  if(zmin>zmax)return 0;
  ++visited;
#ifdef FAST9847
  if(n==9847)return screen9847(d,r);
  if(pair)return screen_pair(d,r);
  if(!bs_target->specialized && (n%9==3||n%9==6)){
   if(d%3==0)return 0;
   // Non-cube-free ±3: residue and sign still hold, reciprocity is off.
   I top=I(std::min(U(cr),zmax));
   if(zmin<=U(top)&&d<=2*U(cr+1))
    for(I z=-top;z<=top;z++)if(U(std::abs(z))>=zmin&&exact(d,z))return 1;
   U low=std::max({zmin,U(cr)+1,canonical_lower(d)});
   return low<=zmax?packed9(d,r,low,bs_target->sum_sign(d),*bs_target):0;
  }
#endif
  if(bs_target&&bs_target->specialized)return screen9(d,r,*bs_target);
  // Generic targets also have z = n - (x+y) mod 3. Above
  // 2*(cr+1), |z|<=cr is impossible since |x^3+y^3|>=d^3/4.
  if(d>2*U(cr+1)){
   zmin=std::max({zmin,U(cr)+1,canonical_lower(d)});
   if(zmin>zmax)return 0;
#ifdef FAST9847
   if(d%3){
    auto* masks=&pair_target(n);
    return pair_large(d,r,masks);
   }
   // When 3 divides d, a root progression cannot be thinned by
   // stride three. Intersect full stride-one residue masks instead.
   const auto& masks=packed_target<1>(n);
   U rem=zmin%d;
   for(U root:r)for(int neg=0;neg<2;neg++){
    U v=neg&&root?d-root:root;
    U u=zmin+(v>=rem?v-rem:v+d-rem);
    while(u<=zmax){
     U left=zmax-u;
     bool more=left/64>=d;
     U live=more?~U(0):~U(0)>>(63-left/d);
     U bits=masks.word(neg,d,u,live);
     while(bits){
      U i=__builtin_ctzll(bits),magnitude=u+i*d;
      ++positions;
      if(exact(d,neg?-I(magnitude):I(magnitude)))return 1;
      bits&=bits-1;
     }
     if(!more)break;
     u+=64*d;
     if((++ticks&4095)==0&&cancelled())return 2;
    }
   }
   return 0;
#endif
  }
  U steps=(zmax-zmin)/d;if(steps>1022)return dense(d,r);U cap=2*steps+4;if(r.size()>100000/cap)return dense(d,r);
  if(zmax<=U(INT64_MAX)-d && d<=U(INT64_MAX)/2){if(zmax<=FAST_Z)return short_screen<I,true>(d,r);return short_screen<I,false>(d,r);}
  return short_screen<W,false>(d,r);
 }
 template<class Coord,bool Fast> int short_screen(U d,const Roots&r){
  U dm=d%M,d2=dm*dm%M,delta3=(M-6*d2%M)%M;
  U d81=d%81;const uint8_t* row=three+d81*81;
  const auto& filter=short_filter()[d%2];U pos=0;
  for(U root:r)for(int j=0;j<(zmin?2:1);++j){I a=j?I(zmin):-I(zmax),b=j?I(zmax):zmin?-I(zmin):I(zmax);
   U am; if constexpr(sizeof(Coord)==8)am=U((a%I(d)+I(d))%I(d));else am=mod(a,d);
   Coord z=Coord(a)+Coord(difference(root,am,d));if(z>b)continue;
   I zi=I(z);U zm=U((zi%I(M)+I(M))%I(M)),z81=U((zi%81+81)%81);
   U w;if constexpr(Fast)w=mod((W(n)-cube(zi))/d,M);else w=quotient_mod(n,zi,d,M);U f=(M-(3*zm*zm+3*zm*dm+d2)%M)%M,g=(M-(6*zm*dm+6*d2)%M)%M;
   for(;z<=b;z+=I(d)){
    ++pos;
    if(row[z81]){U v=(z>cr?5*M-4*w-d2: M+4*w-d2)%M;if(filter[v]&&(Fast?exact_fast(d,I(z)):exact(d,I(z)))){positions+=pos;return 1;}}
    w+=f;if(w>=M)w-=M;f+=g;if(f>=M)f-=M;g+=delta3;if(g>=M)g-=M;z81+=d81;if(z81>=81)z81-=81;
   }
  }positions+=pos;return 0;
 }
#ifdef FAST9847
#include "tails.hpp"
#endif
 int prime(U p){if(p==1)return lo<=1&&allowed(1)?screen(1,Roots{0}):0;if(p>hi||(lo+p-1)/p>hi/p)return 0;
#ifdef FAST9847
  if(!enumerate_only)
   return shared_prime(p);
#endif
  if(hi/p<=COFACTOR&&(p>hi/p||p>=64)){
   for(U q=p;q<=hi;){
   Roots t=roots(p,q);
   if(t.empty())break;U cap=hi/q,lim=1;while(lim<cap)lim*=2;lim=std::min(lim,COFACTOR);const auto& rows=table(lim);auto it=std::lower_bound(rows.begin(),rows.end(),(lo+q-1)/q,[](auto&a,U m){return a.m<m;});for(;it!=rows.end()&&it->m<=cap;++it){U d=it->m*q;if(it->largest<p&&allowed(d)){int rc=screen(d,combine(it->m,it->roots,q,t));if(rc)return rc;}}if(q>hi/p)break;q*=p;}return 0;
  }
  size_t idx=std::upper_bound(small.begin(),small.end(),std::min(p-1,hi/p))-small.begin();
  // init_primes(hi) guarantees min(p-1,hi/p) is within the prime table.
  for(U q=p;q<=hi;){Roots t=roots(p,q);if(t.empty())break;auto test=[&](U d,const Roots&r,U){return d>=lo&&allowed(d)?screen(d,r):0;};int rc=products(hi,idx,q,t,p,test);if(rc)return rc;if(q>hi/p)break;q*=p;}return 0;
 }
};
// A block only needs smaller factors up to min(p-1,hi/p). Avoid allocating
// enormous tables for direct high-prime API calls; production maps the stage table.
static void init_job_primes(U hi,const U* primes,U count){U need=COFACTOR;for(U i=0;i<count;++i){U p=primes[i];if(p>=2&&p<=hi)need=std::max(need,std::min(p-1,hi/p));}init_primes(need*need);}
extern "C" int cubes_native_abi(){return 16;}
static int cubes_native(const Region& region,U n,U lo,U hi,U zmin,U zmax,I cr,U mask,const uint8_t* three,const U* primes,U count,Callback cb,U* answer,U* stats,const uint32_t* stop){
 if(!n||n>N_LIMIT||!lo||lo>hi||hi>D_LIMIT||zmin>zmax||zmax>Z_LIMIT)return -1;
 try{if(stopped(stop))return 2;init_job_primes(hi,primes,count);Engine e{n,lo,hi,zmin,zmax,mask,cr,three,cb,answer,stop};int rc=0; e.region=region; e.bs_target=&bs9::target(n);
#ifdef FAST9847
  if(n<=10000&&(n%9==2||n%9==7||n==9847))e.pair=&pair_target(n);
#endif
  try{for(U i=0;i<count;++i){if(e.cancelled()){rc=2;break;}rc=e.prime(primes[i]);if(rc)break;}}catch(const Cancelled&){rc=2;}
  stats[0]=U(std::min(e.visited,UW(UINT64_MAX)));stats[1]=U(std::min(e.positions,UW(UINT64_MAX)));return rc;}catch(...){return -2;}
}
extern "C" int cubes_roots(U n,U p,U q,U* out,U cap){if(!n||n>N_LIMIT||p<2||p>q||q>D_LIMIT)return -1;try{auto r=roots_for(n,p,q);if(r.size()>cap)return -1;std::copy(r.begin(),r.end(),out);return int(r.size());}catch(...){return -2;}}

extern "C" int cubes_enumerate(U n,U lo,U hi,U mask,const U* primes,U count,Callback cb){
 if(!n||n>N_LIMIT||!lo||lo>hi||hi>D_LIMIT)return -1;
 try{init_job_primes(hi,primes,count);Engine e{n,lo,hi,0,0,mask,0,nullptr,cb,nullptr};e.enumerate_only=true;for(U i=0;i<count;++i){int rc=e.prime(primes[i]);if(rc)return rc;}return 0;}catch(...){return -2;}
}

// Diagnostic API used by differential tests; not used in the production loop.
extern "C" int cubes_admissible(U n,U d,I z){try{if(!n||n>N_LIMIT||!d||d>D_LIMIT)return -1;auto& t=bs9::target(n);if(!t.specialized)return 1;if(d%3==0)return 0;I s=t.sum_sign(d)*I(d);bool positive=z<0||(z<=10000&&cube(z)<n);if((positive?1:-1)!=t.sum_sign(d))return 0;return t.admissible(s,z);}catch(...){return -2;}}
#ifdef FAST9847
extern "C" int fast9847_enabled(){return 1;}
extern "C" int shared_crt_enabled(){return 1;}
extern "C" int packed_bs_enabled(){return 1;}

extern "C" int check_roots(U n,U p){
 Engine e{n,1,p,0,p,0,21,nullptr,nullptr,nullptr};
 Roots a=e.prime9847(p),b=roots_for(n,p,p);
 std::sort(a.begin(),a.end());std::sort(b.begin(),b.end());
 if(a!=b)return 0;
 for(U r:a)if(cube_mod(r,p)!=n%p)return 0;
 return 1;
}
extern "C" U pair_bits(U n,int neg,U d,U u){
 return pair_target(n).word(neg,d,u,~U(0));
}
extern "C" int pair_shift(U n,int neg,U d,U u){
 return pair_target(n).skip[neg][d%81][u%3];
}
#endif
// Native segmented prime interface. 1 is the special class d=1.
extern "C" int scan_region(U n,U lo,U hi,U l,U h,I cr,U mask,U start,U end,
 U split,U old_z,U old_c,U top,U new_c,
 U* answer,U* stats,const uint32_t* stop){
 if(n<1||n>10000||start<1||end<start||end-start>=1048576||end>hi)return -1;
 if(hi>D_LIMIT||top>Z_LIMIT||old_z>Z_LIMIT||split>D_LIMIT||
    UW(old_c)*split>Z_LIMIT||UW(new_c)*hi>Z_LIMIT)return -1;
 if(stopped(stop))return 2;
 Region region{split,old_z,old_c,top,new_c,l,h};
 static std::vector<U> primes(524300);
 static const auto ones=[](){std::array<uint8_t,6561> m{};m.fill(1);return m;}();
 const int first=start==1;
 primes[0]=1;
 int count=cubes_primes(start,end,primes.data()+first,primes.size()-first);
 if(count<0)return -3;
 return cubes_native(region,n,lo,hi,l,h,cr,mask,ones.data(),primes.data(),count+first,nullptr,answer,stats,stop);
}

extern "C" int scan(U n,U lo,U hi,U l,U h,I cr,U mask,U start,U end,
 U* answer,U* stats,const uint32_t* stop){
 return scan_region(n,lo,hi,l,h,cr,mask,start,end,0,0,0,h,0,answer,stats,stop);
}
