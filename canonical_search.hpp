// Included inside Engine. All skips are necessary conditions for canonical
// solutions; the small |z| <= floor(cuberoot(n)) cases retain the broad search.
// This loose rational lower bound is safe even for negative z and finite n:
// (u+d)^3 <= 2u^3+n <= 2(u+c)^3, c=floor(cuberoot(n))+1.
// Hence d < (cuberoot(2)-1)u+2c, and 3847/1000 < 1/(cuberoot(2)-1).
U canonical_lower(U d) const {
 W k=W(d)-2*(W(cr)+1);if(k<=0)return 0;W u=k*3847/1000;
 return u>W(Z_LIMIT)?Z_LIMIT+1:U(u);
}
bool finish_solution(U d,I z,W s,W t){
 // d is positive, so cancellation can only involve z. Keep the zero and unit pairs.
 if((z>1 || z< -1) && (s+t==-2*W(z) || s-t==-2*W(z)))return false;
 // For |z|>cr, both reconstructed components must have magnitude >= |z|.
 // They must have opposite signs in the canonical ordering. Equal heights
 // are deliberately permitted. Small exceptions are searched without this cut.
 if(bs_target&&bs_target->specialized&&(z>cr||z< -cr)){
  W u=z<0?-W(z):W(z);if(t<W(d)+2*u)return false;
 }
 // For n=2k^3 and a pair summing to 2k, the remaining coordinate
 // determines that unordered pair. Keep the three witness scales only.
 W x=(s+t)/2,y=(s-t)/2;
 auto omit=[&](W pair_sum,W other){
  if(pair_sum<2 || pair_sum>34 || pair_sum%2)return false;
  W k=pair_sum/2;
  return 2*k*k*k==n && other!=0 &&
         !(k%4==0 && other==-6*(k/4)) &&
         !(k%9==0 && other==-6*(k/9));
 };
 if(omit(s,z)||omit(x+z,y)||omit(y+z,x))return false;
 found.push_back({x,y,z});return false;
}
struct Class9 {U offset;bs9::Bits chars;};
// Add a coprime t-modulus to the current wheel by explicit CRT. We carry the
// complete local character triple set, not just independent projections.
static void lift9(std::vector<Class9>& classes,U& period,U m,const std::vector<Class9>& local,U count,bool characters){
 std::vector<Class9> next;next.reserve(classes.size()*local.size());U inverse=inv(period%m,m);
 std::vector<Class9> transformed;transformed.reserve(local.size());for(auto b:local)transformed.push_back({b.offset*inverse%m,b.chars});
 for(auto a:classes){U shift=(a.offset%m)*inverse%m;for(auto b:transformed){U j=b.offset>=shift?b.offset-shift:b.offset+m-shift;U k=a.offset+period*j;if(k>=count)continue;
  bs9::Bits c=characters?bs9::combine_chars(a.chars,b.chars):a.chars;if(c)next.push_back({k,c});}}
 classes.swap(next);period*=m;
}
int wheel9(U d,I z0,U stride,I sign,U count,bs9::Target& target){
 if(count<65536)return dense_batch(d,z0,stride,sign,count);
 I s=sign*I(d);W step=W(d)*stride;bs9::Bits initial=target.three_options(s,z0);if(!initial)return 0;
 // The 27-adic quotient residue is constant along an 81-lifted progression.
 U dm=d%M,zm=mod(z0,M),ds=mul(dm,stride,M),w0=quotient_mod(n,z0,d,M);
 U c0=mod(4*W(sign)*w0-mul(dm,dm,M),M),c1=mod(-12*W(sign)*mul(mul(zm,zm,M),stride,M),M),c2=mod(-12*W(sign)*mul(mul(zm,ds,M),stride,M),M),c3=mod(-4*W(sign)*mul(mul(ds,ds,M),stride,M),M);
 U v27=c0%27;if(v27%3||!qr(v27/3,9))return 0;
 std::array<uint8_t,64> parity{};U pn=0;for(U k=0;k<64;++k){U v=(((c3*k+c2)*k+c1)*k+c0)&63,q=v*43&63;parity[k]=qr(q,64)&&q%4==d%2;pn+=parity[k];}if(!pn)return 0;
 U pm=64;while(pm>1&&std::equal(parity.begin(),parity.begin()+pm/2,parity.begin()+pm/2))pm/=2;
 constexpr U CAP=8192;U period=1;std::vector<Class9> classes{{0,initial}};bool full=true;
 // Factorized A_d(q): each local p^e can be lifted independently because
 // the t-periods divide pairwise coprime p-powers. When a large local period
 // is uneconomical, defer it to the full character check on survivors.
 for(auto& f:target.factors){U m=f.q/std::gcd(U(step%f.q),U(f.q));
  if(m==1){bs9::Bits b=f.local(n,mod(s,f.q),mod(z0,f.q));for(auto& a:classes)a.chars=bs9::combine_chars(a.chars,b);classes.erase(std::remove_if(classes.begin(),classes.end(),[](auto a){return !a.chars;}),classes.end());}
  else if(m<=count/2&&period*m<=count*4&&classes.size()*m<=CAP*2){
   std::vector<Class9> local;U zz=mod(z0,f.q),delta=U(step%f.q),ss=mod(s,f.q);
   for(U j=0;j<m;++j){auto b=f.local(n,ss,zz);if(b)local.push_back({j,b});zz+=delta;if(zz>=f.q)zz-=f.q;}
   if(local.empty())return 0;if(classes.size()*local.size()<=CAP)lift9(classes,period,m,local,count,true);else full=false;
  }else full=false;
  if(classes.empty())return 0;
 }
 if(full){classes.erase(std::remove_if(classes.begin(),classes.end(),[](auto a){return !bs9::good(a.chars);}),classes.end());if(classes.empty())return 0;}
 // Intersect the 2-adic discriminant/parity conditions with already lifted
 // 2-power character constraints (if any). This is a general CRT lift.
 bool parity_lifted=pm==1;U add=pm/std::gcd(period,pm);
 if(!parity_lifted&&period*add<=count*2&&classes.size()*add<=CAP*8){std::vector<Class9> next;next.reserve(std::min(U(classes.size())*add,CAP));bool overflow=false;
  for(auto a:classes){for(U j=0;j<add;++j){U k=a.offset+period*j;if(k<count&&parity[k&(pm-1)]){next.push_back({k,a.chars});if(next.size()>CAP){overflow=true;break;}}}if(overflow)break;}
  if(!overflow){classes.swap(next);period*=add;parity_lifted=true;if(classes.empty())return 0;}}
 struct Choice{bs9::Aux* aux;const uint8_t* row;U size;double score;bool lifted=false;};std::vector<Choice> choices;
 // Auxiliary primes not dividing d or n; a row is S_d(p) in z-coordinates.
 // Selectivity per log modulus follows Algorithm 3.5. We retain other rows
 // as bitmap tests, rather than multiplying into an excessively large wheel.
 U maxp=count<4096?31:count<100000?97:255;
 for(auto& a:target.aux){U p=a.p;if(p>maxp)break;if(d%p==0)continue;U ss=mod(s,p);const auto* row=a.row(n,ss);U size=a.counts[ss];if(!size)return 0;if(size==p)continue;
  choices.push_back({&a,row,size,std::log(double(size))/std::log(double(p)),false});}
 std::sort(choices.begin(),choices.end(),[](auto&a,auto&b){return a.score<b.score;});
 for(auto& a:choices){U p=a.aux->p;if(period*p>count*2||classes.size()*a.size>CAP)continue;
  U zz=mod(z0,p),delta=U(step%p);std::vector<Class9> local;local.reserve(a.size);
  for(U j=0;j<p;++j){if(a.row[zz])local.push_back({j,1});zz+=delta;if(zz>=p)zz-=p;}
  lift9(classes,period,p,local,count,false);a.lifted=true;if(classes.empty())return 0;
 }
 // Convert remaining z bitmaps to t-residue bitmaps once. Limit the number
 // of late filters: exact() already includes the original QR primes.
 struct Late{U p,recip;std::array<uint8_t,256> ok;U rem(U k)const{U r=k-((k*recip)>>32)*p;return r>=p?r-p:r;}};std::vector<Late> late;
 for(auto& a:choices){if(a.lifted)continue;U p=a.aux->p,zz=mod(z0,p),delta=U(step%p);Late t{};t.p=p;t.recip=(U(1)<<32)/p;
  for(U j=0;j<p;++j){t.ok[j]=a.row[zz];zz+=delta;if(zz>=p)zz-=p;}late.push_back(t);if(late.size()==8)break;}
 U d2=dm*dm%M,polled=0;const auto& filter=short_filter()[d%2];
 for(auto a:classes)for(U k=a.offset;k<count;k+=period){if((++polled&4095)==0&&cancelled())return 2;++positions;if(!parity_lifted&&!parity[k&(pm-1)])continue;bool ok=true;for(auto& t:late)if(!t.ok[t.rem(k)]){ok=false;break;}if(!ok)continue;
  I z=I(W(z0)+k*step);U w=quotient_mod(n,z,d,M),v=mod(4*W(sign)*w-d2,M);if(filter[v]&&(full||target.admissible(s,z))&&exact(d,z))return 1;}
 return 0;
}
// A signed interval where s=sign*d is fixed. For short runs check the
// cheap 81-adic table before computing the quotient. For long runs lift
// to the actual 81-adic classes then use the factorized CRT wheel.
int interval9(U d,const Roots& roots,I a,I b,I sign,bs9::Target& target){
 if(a>b)return 0;I s=sign*I(d);U dm=d%M,d2=dm*dm%M;
 const auto& filter=short_filter()[d%2];const auto* row=target.three.data()+mod(s,81)*81;
 U d81=d%81,am=bs9::imod(a,d);const auto& offsets=target.base_offsets[d81];
 for(U root:roots){W first=W(a)+(root>=am?root-am:root+d-am);if(first>b)continue;U count=U(W(b)-first)/d+1;
  U r=bs9::imod(I(first),81);
  if(count<=4){for(U k=0;k<count;++k){if(row[r]){++positions;I z=I(first+W(k)*d);U w=quotient_mod(n,z,d,M),v=mod(4*W(sign)*w-d2,M);if(filter[v]&&target.admissible(s,z)&&exact(d,z))return 1;}r+=d81;if(r>=81)r-=81;}continue;}
  U shift=r*target.inverse81[d81]%81;constexpr U stride=81;W step=W(d)*stride;
  for(U base:offsets){U k=base>=shift?base-shift:base+81-shift;if(k>=count)continue;W z=first+W(k)*d;
   if(count<=128){for(;z<=b;z+=step){++positions;U w=quotient_mod(n,I(z),d,M),v=mod(4*W(sign)*w-d2,M);if(filter[v]&&target.admissible(s,I(z))&&exact(d,I(z)))return 1;}continue;}
   for(;z<=b;){if(cancelled())return 2;U batch=U(std::min(W(10000000),(W(b)-z)/step+1));int rc=wheel9(d,I(z),stride,sign,batch,target);if(rc)return rc;z+=step*batch;}
  }
 }
 return 0;
}
#ifdef FAST9847
#include "packed.hpp"
#endif
int screen9(U d,const Roots& roots,bs9::Target& target){
 if(d%3==0)return 0;I sign=target.sum_sign(d);U low=std::max({zmin,U(cr)+1,canonical_lower(d)});
 // Outside the small exceptional interval, s and z have opposite signs.
 if(low<=zmax){I a=sign>0?-I(zmax):I(low),b=sign>0?-I(low):I(zmax);int rc;
#ifdef FAST9847
 if((zmax-low)/d<1000000)rc=packed9(d,roots,low,sign,target);
 else
#endif
 rc=interval9(d,roots,a,b,sign,target);if(rc)return rc;}
 // Preserve all exceptional small-z cases, including equal magnitudes and
 // cubes of the same sign. For positive n and |z|<=cr, n-z^3>=0.
 U top=std::min(zmax,U(cr));if(sign>0&&zmin<=top&&d<=2*U(cr+1)){int rc=interval9(d,roots,-I(top),-I(zmin),1,target);if(rc)return rc;
  U start=std::max(zmin,U(1));if(start<=top)return interval9(d,roots,I(start),I(top),1,target);}
 return 0;
}
