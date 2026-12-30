// Packed masks for strides 3 and 9. For a signed sum s=x+y each bit is a necessary
// local condition, evaluated on a progression of magnitudes u+Stride*d*i.
template<int Stride,int P,int Q=P> struct PairWords {
 U bits[2][P][P]{};
 explicit PairWords(int n) {
  auto cb=[](int x){return ((x*x*x)%Q+Q)%Q;};
  for(int s=0;s<P;++s){
   bool pair[Q]{},ok[P]{};
   for(int x=0;x<P;++x)pair[(cb(x)+cb(s-x))%Q]=true;
   for(int z=0;z<P;++z)ok[z]=pair[(n%Q+Q-cb(z))%Q];
   // Both signs use the same progression in signed z. Fill each
   // cycle backwards, reusing 63 bits from the following position.
   int step=Stride*s%P,cycles=std::gcd(step,P);
   for(int start=0;start<cycles;++start){
    int z=start;
    U word=0;
    for(int i=0;i<64+P/cycles;++i){
     word=(word<<1)|U(ok[z]);
     if(i>=64){
      bits[0][(P-s)%P][z]=word;
      bits[1][s][(P-z)%P]=word;
     }
     z+=step;if(z>=P)z-=P;
    }
   }
  }
 }
 inline U get(int neg,U d,U u)const{return bits[neg][d%P][u%P];}
};
template<int S> struct PackedTarget {
 U n;
 PairWords<S,81,243> three;
 PairWords<S,32> binary;
 PairWords<S,7> p7;
 PairWords<S,13> p13;
 PairWords<S,19> p19;
 PairWords<S,31> p31;
 PairWords<S,37> p37;
 PairWords<S,43> p43;
 PairWords<S,11> p11;
 PairWords<S,17> p17;
 PairWords<S,23> p23;
 PairWords<S,29> p29;
 // first allowed shift indexed by sign, d mod 81, first magnitude mod S
 int8_t skip[2][81][S];
 explicit PackedTarget(int k):n(k),three(k),binary(k),p7(k),p13(k),p19(k),
 p31(k),p37(k),p43(k),p11(k),p17(k),p23(k),p29(k){
  // With 3 not dividing d, 81/S steps visit the whole class mod 81.
  for(int neg=0;neg<2;neg++)for(int d=0;d<81;d++)for(int u=0;u<S;u++){
   auto& shift=skip[neg][d][u];shift=-1;
   if(d%3==0)continue;
   for(int i=0;i<S;i++)if(three.get(neg,d,u+i*d)){
     if(shift>=0)throw std::runtime_error("ambiguous packed progression");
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
using PairTarget=PackedTarget<3>;
template<int S> static PackedTarget<S>& packed_target(U n){
 static std::unique_ptr<PackedTarget<S>> current;
 if(!current||current->n!=n)current=std::make_unique<PackedTarget<S>>(n);
 return *current;
}
static PairTarget& pair_target(U n){return packed_target<3>(n);}
