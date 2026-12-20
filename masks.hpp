// For fixed s=x+y, enumerate every allowed z via x^3+(s-x)^3+z^3.
// Bits index 64 consecutive steps of size d. Negative z is handled by
// reflecting the residue of the first term and the step together.
template<int P,int Q=P> struct Sieve9847 {
 U bits[2][P][P]{};
 Sieve9847(){
  auto cb=[](int x){return ((x*x*x)%Q+Q)%Q;};
  for(int s=0;s<P;s++){
   bool sum[Q]{},ok[P]{};
   for(int x=0;x<P;x++)sum[(cb(x)+cb(s-x))%Q]=true;
   for(int z=0;z<P;z++)ok[z]=sum[(9847-cb(z))%Q];
   for(int neg=0;neg<2;neg++){
    int d=neg?s:(P-s)%P;
    for(int u=0;u<P;u++){
     int z=neg?(P-u)%P:u;
     for(int i=0;i<64;i++){
      if(ok[z])bits[neg][d][u]|=U(1)<<i;
      z+=P-s;if(z>=P)z-=P;
     }
    }
   }
  }
 }
 inline U get(bool neg,U d,U u)const{return bits[neg][d%P][u%P];}
};
template<int P,int Q=P> static const Sieve9847<P,Q> sieve9847;
