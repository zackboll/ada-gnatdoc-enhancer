--  SPDX-License-Identifier: Apache-2.0
--  Synthetic GNATDOC-PUBLICATION-001 fixture: every declaration form whose
--  overriding indicator or abstract/null completion GNATdoc 26.0.0 omits.
with Ada.Finalization;
package Markers is

   --  Interface with abstract and null primitives.
   type Store is limited interface;

   --  Abstract procedure on one line.
   procedure Open (Item : in out Store) is abstract;

   --  Abstract function.
   function Count (Item : Store) return Natural is abstract;

   --  Null procedure.
   procedure Reset (Item : in out Store) is null;

   --  Abstract function with a default expression.
   function Size (Item : Store; Extra : Natural := 0) return Natural is abstract;

   --  Abstract procedure with an anonymous access-to-subprogram formal.
   procedure Visit
     (Item    : Store;
      Process : not null access procedure (Name : String)) is abstract;

   --  Implementation of the interface.
   type Child is new Store with null record;

   --  Overriding indicator on the same line.
   overriding procedure Open (Item : in out Child);

   --  Overriding indicator on its own line.
   overriding
   function Count (Item : Child) return Natural;

   --  Not overriding, same line.
   not overriding procedure Close (Item : in out Child);

   --  Overriding null procedure.
   overriding procedure Reset (Item : in out Child) is null;

   --  Overriding expression function.
   overriding function Size (Item : Child; Extra : Natural := 0) return Natural is (Extra);

   --  Overriding with the access formal.
   overriding procedure Visit
     (Item    : Child;
      Process : not null access procedure (Name : String));

   --  Not overriding; formals continue below the indicator line.
   not overriding procedure Flush (Item  : in out Child;
                                   Force : Boolean := False);

   --  Second interface. (A root tagged record type is avoided: GNATdoc
   --  26.0.0 links its index entry to a page it does not generate, U3.)
   type Shape is limited interface;

   --  Not overriding abstract function, indicator on its own line.
   not overriding
   function Empty (Item : Shape) return Boolean is abstract;

   --  Null procedure of an abstract type.
   procedure Clear (Item : in out Shape) is null;

   --  Null overloads that differ only in the formal.
   procedure Note (Value : Integer) is null;

   --  Second overload.
   procedure Note (Amount : Float) is null;

   --  Ordinary declaration without markers (exact identity).
   procedure Plain (Item : Child);

   --  Controlled type; its parent operation is declared in another package.
   type Guard is new Ada.Finalization.Limited_Controlled with null record;

   --  Overriding overload, declared first.
   overriding procedure Finalize (Object : in out Guard);

   --  Ordinary overload.
   procedure Finalize (Value : Integer);

   --  Renaming of an overloaded name.
   procedure Finish (Value : Integer) renames Finalize;

end Markers;
