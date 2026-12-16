--  SPDX-License-Identifier: Apache-2.0
--  Primitive operations whose indicators and completions GNATdoc omits.
package Forms is

   --  An interface. (A root tagged record type is avoided: GNATdoc
   --  links it to a page that it does not write.)
   type Root is limited interface;

   --  Abstract operation.
   --  @param Item The object.
   procedure Parallel (Item : in out Root) is abstract;

   --  First derived type.
   type Child is limited new Root with null record;

   --  Overriding operation with a body.
   --  @param Item The object.
   overriding procedure Parallel (Item : in out Child);

   --  Second derived type.
   type Other is limited new Root with null record;

   --  Overriding null operation.
   --  @param Item The object.
   overriding procedure Parallel (Item : in out Other) is null;

end Forms;
