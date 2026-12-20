// Factorized Booker–Sutherland Definition 3.1 admissibility, for cube-free
// targets n = +/-3 (mod 9). Included after the native arithmetic helpers.
// A character triple occupies six bits; 3 denotes a zero character.
namespace bs9 {
using Bits=uint64_t;
inline unsigned pack(unsigned a,unsigned b,unsigned c){return a|b<<2|c<<4;}
inline unsigned add(unsigned a,unsigned b){return a==3||b==3?3:(a+b)%3;}
inline unsigned sum(unsigned a,unsigned b){return pack(add(a&3,b&3),add(a>>2&3,b>>2&3),add(a>>4,b>>4));}
inline unsigned pop(Bits& b){unsigned i=__builtin_ctzll(b);b&=b-1;return i;}
inline Bits combine_chars(Bits a,Bits b){static const auto table=[](){std::array<std::array<Bits,64>,64> t{};for(unsigned i=0;i<64;++i)for(unsigned j=0;j<64;++j)t[i][j]=Bits(1)<<sum(i,j);return t;}();Bits r=0;while(a){unsigned x=pop(a);for(Bits t=b;t;)r|=table[x][pop(t)];}return r;}
inline bool good(Bits b){constexpr Bits good=(Bits(1)<<0)|(Bits(1)<<3)|(Bits(1)<<12)|(Bits(1)<<15)|(Bits(1)<<48)|(Bits(1)<<51)|(Bits(1)<<60)|(Bits(1)<<63);return b&good;}
inline U imod(I x,U p){I r=x%I(p);return r<0?r+p:r;}
struct Factor {
 unsigned p,e,q,omega=0;std::vector<uint16_t> inverse,sqrt1;std::vector<uint8_t> ratio;uint8_t infinity=0;
 std::vector<Bits> cache;std::vector<uint8_t> ready;
 using F=std::pair<U,U>;
 F ff(F a,F b)const{return {mod(W(a.first)*b.first-W(a.second)*b.second,p),mod(W(a.first)*b.second+W(a.second)*b.first-W(a.second)*b.second,p)};}
 unsigned symbol(U x,U y)const{
  U a=(p-y)%p,b=(x+p-y)%p;
  if(p%3==2){F v{a,b},r{1,0};U k=(U(p)*p-1)/3;while(k){if(k&1)r=ff(r,v);k>>=1;if(k)v=ff(v,v);}if(r==F{0,0})return 3;if(r==F{1,0})return 0;if(r==F{0,1})return 1;if(r==F{p-1,p-1})return 2;throw std::runtime_error("cubic character");}
  U other=omega*omega%p,u=power((a+b*omega)%p,(p-1)/3,p),v=power((a+b*other)%p,(p-1)/3,p);
  if(!u||!v)return 3;return ((u==1?0:u==omega?1:2)+(v==1?0:v==other?1:2))%3;
 }
 Factor(unsigned pp,unsigned ee):p(pp),e(ee),q(e==1?p:p*p),inverse(p),sqrt1(p,UINT16_MAX),ratio(p){
  if(p%3==1){U a=2;while((omega=power(a,(p-1)/3,p))==1)++a;}
  inverse[1]=1;for(U i=2;i<p;++i)inverse[i]=p-(U(p/i)*inverse[p%i])%p;
  for(U i=0;i<p;++i)sqrt1[i*i%p]=i;
  // Multiplication by a nonzero rational scalar leaves the cubic symbol unchanged.
  for(U i=0;i<p;++i)ratio[i]=symbol(i,1);infinity=symbol(1,0);
  if(q<=128){cache.resize(q*q);ready.resize(q*q);}
 }
 unsigned chr(U x,U y)const{unsigned c=y?ratio[x*inverse[y]%p]:x?infinity:3;return c==3?3:c*e%3;}
 Bits local(U n,U s,U z){
  s%=q;z%=q;U key=s*q+z;if(!ready.empty()&&ready[key])return cache[key];
  I A=3*I(s),B=-3*I(s)*s,C=I(s*s*s+z*z*z)-I(n%q);
  // At p^2 a singular root must already satisfy the congruence mod p^2.
  Bits out=0;auto record=[&](U x){I f=A*I(x)*I(x)+B*I(x)+C;if(imod(f,p))return;
   if(e==2&&imod(f,q)&&imod(2*A*I(x)+B,p)==0)return;
   U y=(s%p+p-x)%p,zz=z%p;out|=Bits(1)<<pack(chr(x,y),chr(x,zz),chr(y,zz));};
  U ap=imod(A,p),bp=imod(B,p),cp=imod(C,p);
  if(p==2||!ap){if(p==2||!cp){for(U x=0;x<p;++x)record(x);}}
  else{U delta=mod(W(bp)*bp-4*W(ap)*cp,p);U t=sqrt1[delta];if(t!=UINT16_MAX){U v=inverse[2*ap%p];record((t+p-bp)*v%p);if(t)record((2*p-t-bp)*v%p);}}
  if(!ready.empty()){cache[key]=out;ready[key]=1;}return out;
 }
};
struct Aux {
 unsigned p;std::vector<uint8_t> mask,counts,ready;std::vector<unsigned> cubes,squares;
 explicit Aux(unsigned pp):p(pp),counts(p),ready(p),cubes(p),squares(p){for(U i=0;i<p;++i){cubes[i]=i*i*i%p;squares[i*i%p]=1;}}
 const uint8_t* row(U n,U s){s%=p;if(mask.empty())mask.resize(p*p);auto* r=mask.data()+s*p;if(!ready[s]){
  // All z for which x^3+(s-x)^3+z^3=n (mod p) has an x.
  // s != 0, p >=5: discriminant of the quadratic in x.
  U ss=s*s%p;U a=12*s%p,b=9*ss%p*ss%p;
  for(U z=0;z<p;++z){U c=(cubes[s]+cubes[z]+p-n%p)%p;r[z]=squares[(b+p-a*c%p)%p];counts[s]+=r[z];}ready[s]=1;
 }return r;}
};
struct Target {
 U n;int eps;bool specialized;std::vector<Factor> factors;std::vector<Aux> aux;std::array<Bits,81*81> three{};std::array<std::vector<uint8_t>,81> base_offsets;std::array<U,81> inverse81{};
 explicit Target(U nn):n(nn),eps(n%9==3?1:-1),specialized(n<=10000&&(n%9==3||n%9==6)){
  if(!specialized)return;U k=n/3;std::vector<std::pair<U,U>> fs;
  for(U p=2;p<=k/p;++p){if(k%p)continue;U e=0;while(k%p==0){++e;k/=p;}if(e>2){specialized=false;return;}fs.emplace_back(p,e);}if(k>1)fs.emplace_back(k,1);
  for(auto [p,e]:fs)factors.emplace_back(p,e);
  for(unsigned s=0;s<81;++s)for(unsigned z=0;z<81;++z){if(z%3!=unsigned((eps+3)%3)||s%3!=unsigned((2*eps+6)%3))continue;
   Bits b=0;for(I x=(eps+3)%3;x<81;x+=3){I y=(s+81-x)%81;if(imod(x*x*x+y*y*y+I(z)*z*z-I(n%243),243))continue;
    auto ch=[&](I a,I b){return unsigned(imod(eps*((b-a)/3),3));};b|=Bits(1)<<pack(ch(x,y),ch(x,z),ch(y,z));}three[s*81+z]=b;
  }
  for(U d=1;d<81;++d)if(d%3){inverse81[d]=inv(d,81);U ss=mod(W(sum_sign(d))*d,81);for(U j=0;j<81;++j)if(three[ss*81+(j*d)%81])base_offsets[d].push_back(j);}
  for(unsigned p=5;p<256;++p){bool prime=true;for(unsigned q=2;q*q<=p;++q)if(p%q==0){prime=false;break;}if(prime&&n%p)aux.emplace_back(p);}
 }
 I sum_sign(U d)const{return -eps*(d%3==1?1:-1);}
 Bits three_options(I s,I z)const{return three[imod(s,81)*81+imod(z,81)];}
 bool admissible(I s,I z){Bits b=three_options(s,z);if(!b)return false;
  for(auto& f:factors){b=combine_chars(b,f.local(n,imod(s,f.q),imod(z,f.q)));if(!b)return false;}return good(b);
 }
};
// Bounded process-local cache: no gigantic table of all (d,z) modulo 27n.
static std::list<Target> targets;
static Target& target(U n){for(auto i=targets.begin();i!=targets.end();++i)if(i->n==n){targets.splice(targets.begin(),targets,i);return targets.front();}targets.emplace_front(n);if(targets.size()>256)targets.pop_back();return targets.front();}
} // namespace bs9
