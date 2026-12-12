'use strict';
// Research operator only. Positive z points up. All lengths within a run
// (including inventory and current support) must use the same unit.
const model = 'column-balance-lab-v1';

function requireRange(valid, message) {
    if (!valid) throw new RangeError(message);
}
function finite(x) {
    requireRange(Number.isFinite(x), 'Non-finite physical value');
    return x;
}
function fields(obj, keys) {
    requireRange(obj && Object.keys(obj).length === keys.length && keys.every(k=>Object.hasOwn(obj,k)),
        'Unexpected or missing source');
}
function checkedColumn(thickness, density, mantle, water) {
    requireRange(finite(thickness) > 0 && finite(density) > water && density <= mantle,
        'Invalid thickness or density');
    const mass = finite(thickness * density);
    requireRange(mass > 0, 'Unrepresentable mass');
    const buoyancy = finite(thickness * ((mantle - density) / mantle));
    return {thickness, density, mass, buoyancy};
}

function inherit(reference, materials, columns) {
    fields(reference, ['thickness','density','mantle','water','datum','depth']);
    const {thickness,density,mantle,water,datum,depth} = reference;
    requireRange(finite(mantle) > 0 && finite(water) >= 0 && water < mantle, 'Invalid load ratio');
    finite(datum);
    requireRange(finite(depth) >= thickness, 'Reference base below compensation plane');
    requireRange(Array.isArray(columns) && columns.length, 'Empty substrate');
    const ref = checkedColumn(thickness, density, mantle, water);
    const cells = Array.from(columns,c => {
        fields(c, ['material','thickness']);
        requireRange(typeof c.material==='string' && Object.hasOwn(materials,c.material), 'Unknown material');
        const col = checkedColumn(c.thickness,materials[c.material],mantle,water);
        const equilibrium = finite(datum + (col.buoyancy - ref.buoyancy));
        requireRange(depth + (equilibrium - datum) >= col.thickness, 'Base below compensation plane');
        return Object.freeze({...col,material:c.material,equilibrium});
    });
    return Object.freeze({model,reference:Object.freeze({...reference,...ref}),cells:Object.freeze(cells)});
}

function solve(substrate, support, inventory, solveLevel) {
    const {cells,reference:r} = substrate;
    requireRange(substrate.model===model && Array.isArray(support) && support.length===cells.length,
        'Invalid support grid');
    requireRange(finite(inventory)>=0, 'Negative inventory');
    const free = cells.map((c,i)=>finite(c.equilibrium+finite(support[i])));
    const beta = r.water/r.mantle;
    const target = finite((1-beta)*inventory);
    requireRange(!inventory || target>0, 'Unrepresentable inventory');
    const level = finite(target ? solveLevel(free,target) : free.reduce((a,b)=>Math.min(a,b)));
    const refLoad = finite(r.mass+r.mantle*(r.depth-r.thickness));
    let residual = 0;
    let mean = 0;
    const output = cells.map((c,i)=>{
        const depth = finite(Math.max(0,level-free[i])/(1-beta));
        const surface = finite(free[i]-beta*depth);
        requireRange(Math.abs(depth-Math.max(0,level-surface))<=1e-10*inventory,
            'Inconsistent water depth');
        const root = finite(r.depth+(surface-r.datum)-c.thickness);
        requireRange(root>=0, 'Base below compensation plane');
        const load = finite(c.mass+r.mantle*root+r.water*depth);
        const expected = finite(refLoad+r.mantle*support[i]);
        const error = Math.abs(load-expected);
        requireRange(error<=1e-11*Math.max(Math.abs(expected),Math.abs(refLoad)), 'Column imbalance');
        residual = Math.max(residual,error);
        mean += (depth-mean)/(i+1);
        return {free:free[i],surface,depth,load};
    });
    requireRange(Math.abs(mean-inventory)<=1e-10*inventory, 'Water imbalance');
    return {level,inventory,mean,residual,output};
}
module.exports={inherit,solve,model};
