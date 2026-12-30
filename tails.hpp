// Both ±3 and Pair243 rule out 3 dividing d. For generic targets and Fast9847 retain
// prime powers of 3 at the top level and in every recursive branch.
// table() already includes all admissible 3-powers via roots_for().
// A branch already contains primes >= bound. Finish using cofactor rows
// whose largest prime is strictly smaller. Cofactors need not be primes.
Roots crt_buffer;
int cofactor_tail(U m,const Roots& prefix_roots,U bound,U cap){
 U limit=1;
 while(limit<cap)limit*=2;
 auto& rows=table(std::min(limit,COFACTOR));
 U first=(lo+m-1)/m;
 auto it=rows.begin();
 if(first>1)it=std::lower_bound(it,rows.end(),first,[](auto& a,U x){return a.m<x;});
 for(;it!=rows.end()&&it->m<=cap;++it){
  U k=it->m,d=m*k;
  if(it->largest>=bound||empty_column(d)||!allowed(d))continue;
  if(k==1){int rc=screen(d,prefix_roots);if(rc)return rc;continue;}
  // Solve z=b+m*j with j=(a-b)/m mod k. k<=100000.
  const U reciprocal=reciprocals[k];
  U r=small_rem(m,k,reciprocal);
  U v=k<=512 ? inverses[k*(k-1)/2+r] : inv(r,k);
  crt_buffer.clear();
  for(U b:prefix_roots){
   U bm=small_rem(b,k,reciprocal);
   for(U a:it->roots)crt_buffer.push_back(b+m*small_rem((a+k-bm)*v,k,reciprocal));
  }
  int rc=screen(d,crt_buffer);if(rc)return rc;
 }
 return 0;
}
int descend_prefix(U m,const Roots& current,U bound,size_t idx){
 if((++ticks&4095)==0&&cancelled())throw Cancelled{};
 U cap=hi/m;
 if(cap<=COFACTOR && (bound>cap || (bound>=11&&cap<=bound*bound)))
  return cofactor_tail(m,current,bound,cap);
 if(m>=lo&&!empty_column(m)&&allowed(m)){int rc=screen(m,current);if(rc)return rc;}
 if(bound<=2||cap<2)return 0;
 idx=std::upper_bound(small.begin(),small.begin()+idx,cap)-small.begin();
 while(idx){
  U p=small[--idx];
  if(p==3 && (pair || n%9==3 || n%9==6) && n!=9847)continue;
  for(U q=p;q<=cap;){
   // A final power of 2 has no smaller prime descendants.
   if(p!=2||m*q>=lo){
    Roots t=roots(p,q);
    if(t.empty())break;
    int rc=descend_prefix(m*q,combine(m,current,q,t),p,idx);
    if(rc)return rc;
   }
   if(q>cap/p)break;
   q*=p;
  }
 }
 return 0;
}
int shared_prime(U p){
 if(p==3 && (pair || n%9==3 || n%9==6) && n!=9847)return 0;
 if(p>hi/2){
  if(empty_column(p)||!allowed(p))return 0;
  auto t=prime9847(p);
  return t.empty()?0:screen(p,t);
 }
 for(U q=p;q<=hi;){
  auto t=(q==p&&p>ROOT_CACHE_LIMIT)?prime9847(p):roots(p,q);
  if(t.empty())break;
  U cap=hi/q;
  int rc=cap<=COFACTOR&&(p>cap||p>=64)?cofactor_tail(q,t,p,cap):
    descend_prefix(q,t,p,std::upper_bound(small.begin(),small.end(),std::min(p-1,cap))-small.begin());
  if(rc)return rc;
  if(q>hi/p)break;
  q*=p;
 }
 return 0;
}
