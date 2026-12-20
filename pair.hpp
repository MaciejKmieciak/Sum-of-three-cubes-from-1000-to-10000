// ±2 (mod 9) targets. For a signed sum s=x+y each bit is a necessary
// local condition, evaluated on a progression of magnitudes u+3*d*i.
template<int P,int Q=P> struct PairWords {
 U bits[2][P][P]{};
 explicit PairWords(int n) {
  auto cb=[](int x){return ((x*x*x)%Q+Q)%Q;};
  for(int s=0;s<P;++s){
   bool pair[Q]{},ok[P]{};
   for(int x=0;x<P;++x)pair[(cb(x)+cb(s-x))%Q]=true;
   for(int z=0;z<P;++z)ok[z]=pair[(n%Q+Q-cb(z))%Q];
   for(int neg=0;neg<2;++neg){
    int d=neg?s:(P-s)%P;
    for(int u=0;u<P;++u){
     int z=neg?(P-u)%P:u;
     U v=0;
     for(int i=0;i<64;i++){
      if(ok[z])v|=U(1)<<i;
      z=(z+3*(P-s))%P;
     }
     bits[neg][d][u]=v;
    }
   }
  }
 }
 inline U get(int neg,U d,U u)const{return bits[neg][d%P][u%P];}
};
struct PairTarget {
 U n;
 PairWords<81,243> three;
 PairWords<32> binary;
 PairWords<7> p7;
 PairWords<13> p13;
 PairWords<19> p19;
 PairWords<31> p31;
 PairWords<37> p37;
 PairWords<43> p43;
 PairWords<11> p11;
 PairWords<17> p17;
 PairWords<23> p23;
 PairWords<29> p29;
 // first allowed shift indexed by sign, d mod 81, first magnitude mod 3
 int8_t skip[2][81][3];
 explicit PairTarget(int k):n(k),three(k),binary(k),p7(k),p13(k),p19(k),
 p31(k),p37(k),p43(k),p11(k),p17(k),p23(k),p29(k){
  // With 3 not dividing d, the 27 steps visit the whole class mod 81.
  for(int neg=0;neg<2;neg++)for(int d=0;d<81;d++)for(int u=0;u<3;u++){
   auto& shift=skip[neg][d][u];shift=-1;
   if(d%3==0)continue;
   for(int i=0;i<3;i++)if(three.get(neg,d,u+i*d)){
     if(shift>=0)throw std::runtime_error("ambiguous mod 3 progression");
     shift=i;
   }
  }
 }
 inline U word(int neg,U d,U u,U live)const{
   U b=live & three.get(neg,d,u) & binary.get(neg,d,u) & p7.get(neg,d,u);
   if(b)b&=p13.get(neg,d,u)&p19.get(neg,d,u)&p31.get(neg,d,u);
   if(b)b&=p37.get(neg,d,u)&p43.get(neg,d,u)&p11.get(neg,d,u);
   if(b)b&=p17.get(neg,d,u)&p23.get(neg,d,u)&p29.get(neg,d,u);
   return b;
 }
};
static PairTarget& pair_target(U n){
 // One native thread and one active target per process.
 static std::unique_ptr<PairTarget> current;
 if(!current||current->n!=n)current=std::make_unique<PairTarget>(n);
 return *current;
}
