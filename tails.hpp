// A branch already contains primes >= bound. Finish using cofactor rows
// whose largest prime is strictly smaller. Cofactors need not be primes.
Roots scratch9;
int tail9(U m,const Roots& roots9,U bound,U cap){
 U limit=1;
 while(limit<cap)limit*=2;
 auto& rows=table(std::min(limit,COFACTOR));
 U first=(lo+m-1)/m;
 auto it=rows.begin();
 if(first>1)it=std::lower_bound(it,rows.end(),first,[](auto& a,U x){return a.m<x;});
 for(;it!=rows.end()&&it->m<=cap;++it){
  U k=it->m,d=m*k;
  if(it->largest>=bound||!allowed(d))continue;
  if(k==1){int rc=screen(d,roots9);if(rc)return rc;continue;}
  // Solve z=b+m*j with j=(a-b)/m mod k. k<=100000.
  U r=m%k;
  U v=inv(r,k);
  scratch9.clear();
  for(U b:roots9){
   U bm=b%k;
   for(U a:it->roots)scratch9.push_back(b+m*((a+k-bm)*v%k));
  }
  int rc=screen(d,scratch9);if(rc)return rc;
 }
 return 0;
}
int descend9(U m,const Roots& current,U bound,size_t idx){
 if((++ticks&4095)==0&&cancelled())throw Cancelled{};
 U cap=hi/m;
 if(cap<=COFACTOR && (bound>cap || (bound>=11&&cap<=bound*bound)))
  return tail9(m,current,bound,cap);
 if(m>=lo&&allowed(m)){int rc=screen(m,current);if(rc)return rc;}
 if(bound<=2||cap<2)return 0;
 idx=std::upper_bound(small.begin(),small.begin()+idx,cap)-small.begin();
 while(idx){
  U p=small[--idx];
  if(p==3)continue;
  for(U q=p;q<=cap;){
   // A final power of 2 has no smaller prime descendants.
   if(p!=2||m*q>=lo){
    Roots t=roots(p,q);
    if(t.empty())break;
    int rc=descend9(m*q,combine(m,current,q,t),p,idx);
    if(rc)return rc;
   }
   if(q>cap/p)break;
   q*=p;
  }
 }
 return 0;
}
int prime9(U p){
 if(p==3)return 0;
 if(p>hi/2){
  if(!allowed(p))return 0;
  auto t=prime9847(p);
  return t.empty()?0:screen(p,t);
 }
 for(U q=p;q<=hi;){
  auto t=(q==p&&p>ROOT_CACHE_LIMIT)?prime9847(p):roots(p,q);
  if(t.empty())break;
  U cap=hi/q;
  int rc=cap<=COFACTOR&&(p>cap||p>=64)?tail9(q,t,p,cap):
    descend9(q,t,p,std::upper_bound(small.begin(),small.end(),std::min(p-1,cap))-small.begin());
  if(rc)return rc;
  if(q>hi/p)break;
  q*=p;
 }
 return 0;
}
